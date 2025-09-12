#!/usr/bin/env python3
"""
Enterprise repository scanner - scans all organizations in a GitHub Enterprise
and exports repository data to CSV files using PAT authentication.

Based on the RepoList function from CleanUp.py but designed to scan entire enterprises.
"""

import os
import csv
import sys
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from dotenv import load_dotenv

# Check for PyGithub availability
try:
    from github import Github, BadCredentialsException
except ImportError:
    print("Error: PyGithub is required but not installed.")
    print("Install it with: pip install PyGithub")
    sys.exit(1)

# For GraphQL API calls
try:
    import requests
except ImportError:
    print("Error: requests is required but not installed.")
    print("Install it with: pip install requests")
    sys.exit(1)

# Optional imports with fallbacks
try:
    from tqdm import tqdm

    HAS_TQDM = True
except ImportError:
    HAS_TQDM = False

    def tqdm(iterable, **kwargs):
        total = kwargs.get(
            "total", len(iterable) if hasattr(iterable, "__len__") else None
        )
        desc = kwargs.get("desc", "Processing")
        if total:
            print(f"{desc}: 0/{total}")
        return SimpleTqdm(iterable, total, desc)


load_dotenv()

# Configuration
max_workers = min(32, os.cpu_count() + 4)

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("enterprise_scan.log", mode="a"),
    ],
)
logger = logging.getLogger(__name__)


class SimpleTqdm:
    """Simple progress indicator fallback when tqdm is not available."""

    def __init__(self, iterable, total=None, desc="Processing"):
        self.iterable = iterable
        self.total = total
        self.desc = desc
        self.current = 0

    def __iter__(self):
        return self

    def __next__(self):
        try:
            result = next(self.iterable)
            self.update(1)
            return result
        except StopIteration:
            raise

    def update(self, n=1):
        self.current += n
        if self.total:
            print(f"\r{self.desc}: {self.current}/{self.total}", end="", flush=True)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        print()  # New line after progress


def get_pat_token():
    """Get PAT token from environment variables."""
    pat_token = (
        os.getenv("GH_PAT")
        or os.getenv("GH_SOURCE_PAT")
        or os.getenv("GITHUB_PAT")
        or os.getenv("GH_CLASSIC_PAT")
    )

    if not pat_token:
        logger.error("No PAT token found in environment variables")
        print("Error: No PAT token found. Please set one of:")
        print("  - GH_PAT")
        print("  - GH_SOURCE_PAT")
        print("  - GITHUB_PAT")
        print("  - GH_CLASSIC_PAT")
        sys.exit(1)

    logger.info(f"Found PAT token: {pat_token[:7]}...")
    return pat_token


def get_github_client():
    """Create authenticated GitHub client using PAT."""
    pat_token = get_pat_token()
    base_url = os.getenv("source_Git", "https://github.com")

    try:
        if base_url != "https://github.com":
            api_url = f"{base_url}/api/v3"
            logger.info(f"Using GitHub Enterprise at: {api_url}")
            client = Github(base_url=api_url, login_or_token=pat_token)
        else:
            logger.info("Using GitHub.com")
            client = Github(login_or_token=pat_token)

        # Test authentication
        user = client.get_user()
        logger.info(f"Successfully authenticated as user: {user.login}")
        print(f"Authenticated as: {user.login}")

        return client

    except BadCredentialsException:
        logger.error("Authentication failed: Invalid PAT token")
        print("Error: Invalid PAT token")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Failed to create GitHub client: {e}")
        print(f"Authentication error: {e}")
        sys.exit(1)


def execute_graphql_query(query, variables=None):
    """Execute GraphQL query against GitHub API."""
    pat_token = get_pat_token()
    base_url = os.getenv("source_Git", "https://github.com")

    # Determine GraphQL endpoint
    if base_url != "https://github.com":
        graphql_url = f"{base_url}/api/graphql"
    else:
        graphql_url = "https://api.github.com/graphql"

    headers = {
        "Authorization": f"Bearer {pat_token}",
        "Content-Type": "application/json",
    }

    payload = {"query": query}
    if variables:
        payload["variables"] = variables

    try:
        response = requests.post(graphql_url, json=payload, headers=headers)
        response.raise_for_status()
        result = response.json()

        if "errors" in result:
            logger.warning(f"GraphQL errors: {result['errors']}")

        return result

    except requests.RequestException as e:
        logger.error(f"GraphQL request failed: {e}")
        return None


def check_lfs_from_content(gitattributes_content):
    """Check if content contains LFS patterns."""
    if not gitattributes_content:
        return False

    for line in gitattributes_content.splitlines():
        if "filter=lfs" in line:
            return True
    return False


def get_repo_metadata_batch(org_name):
    """Use GraphQL to batch-fetch LFS and webhook data for all repos in an organization."""
    logger.info(f"Fetching LFS and webhook data for {org_name} using GraphQL...")

    query = """
    query($org: String!, $cursor: String) {
      organization(login: $org) {
        repositories(first: 100, after: $cursor) {
          nodes {
            name
            object(expression: "HEAD:.gitattributes") {
              ... on Blob {
                text
              }
            }
            hooks {
              totalCount
            }
          }
          pageInfo {
            hasNextPage
            endCursor
          }
        }
      }
    }
    """

    repo_metadata = {}
    cursor = None
    total_repos = 0

    try:
        while True:
            variables = {"org": org_name}
            if cursor:
                variables["cursor"] = cursor

            result = execute_graphql_query(query, variables)

            if not result or "data" not in result:
                logger.error(f"Failed to fetch GraphQL data for {org_name}")
                break

            if not result["data"]["organization"]:
                logger.warning(
                    f"Organization {org_name} not found or not accessible via GraphQL"
                )
                break

            repos = result["data"]["organization"]["repositories"]["nodes"]

            for repo in repos:
                repo_name = repo["name"]
                gitattributes_content = ""

                if repo["object"] and repo["object"].get("text"):
                    gitattributes_content = repo["object"]["text"]

                has_lfs = check_lfs_from_content(gitattributes_content)
                has_webhooks = repo["hooks"]["totalCount"] > 0

                repo_metadata[repo_name] = {"lfs": has_lfs, "webhooks": has_webhooks}
                total_repos += 1

                if has_lfs:
                    logger.debug(f"LFS detected in {org_name}/{repo_name}")
                if has_webhooks:
                    logger.debug(f"Webhooks detected in {org_name}/{repo_name}")

            page_info = result["data"]["organization"]["repositories"]["pageInfo"]
            if not page_info["hasNextPage"]:
                break

            cursor = page_info["endCursor"]

        lfs_count = sum(1 for metadata in repo_metadata.values() if metadata["lfs"])
        webhook_count = sum(
            1 for metadata in repo_metadata.values() if metadata["webhooks"]
        )

        logger.info(
            f"GraphQL: Processed {total_repos} repos in {org_name} - {lfs_count} with LFS, {webhook_count} with webhooks"
        )
        return repo_metadata

    except Exception as e:
        logger.error(f"Error in GraphQL metadata batch fetch for {org_name}: {e}")
        return {}


def has_lfs_objects(repo):
    """
    Check if repository uses Git LFS by looking for .gitattributes with LFS patterns.
    Based on CleanUp.py has_lfs_objects function.
    """
    try:
        try:
            gitattributes = repo.get_contents(".gitattributes")
        except Exception:
            return False

        content = gitattributes.decoded_content.decode("utf-8")
        for line in content.splitlines():
            if "filter=lfs" in line:
                logger.debug(f"LFS detected in {repo.name}: {line.strip()}")
                return True
        return False

    except Exception as e:
        logger.debug(f"Error checking LFS for {repo.name}: {e}")
        return False


def has_webhooks(repo):
    """
    Check if repository has webhooks configured.
    Based on CleanUp.py has_webhooks function.
    """
    try:
        webhooks = repo.get_hooks()
        return webhooks.totalCount > 0
    except Exception as e:
        logger.debug(f"Error checking webhooks for {repo.name}: {e}")
        return False


def process_repo(repo, org_name, repo_metadata=None):
    """
    Process a single repository and extract information.
    Optimized: Check archived status first and use pre-fetched LFS and webhook data.
    Based on CleanUp.py process_repo function.

    :param repo: Repository object from PyGithub
    :param org_name: Organization name
    :param repo_metadata: Pre-fetched LFS and webhook data from GraphQL (optional)
    """
    try:
        # Check archived status first - this is fast and doesn't require API calls
        is_archived = repo.archived

        if is_archived:
            # Skip expensive checks for archived repos
            logger.debug(f"Skipping expensive checks for archived repo: {repo.name}")
            return {
                "org": org_name,
                "name": repo.name,
                "target_name": f"{org_name}_{repo.name}",
                "skip": "True",  # Always skip archived repos
                "archived": "True",
                "LFS": "False",  # Assume no LFS for archived repos (skip check)
                "Webhooks": "False",  # Assume no webhooks for archived repos (skip check)
            }
        else:
            # For active repos, use GraphQL data if available, otherwise fallback to REST
            if repo_metadata is not None and repo.name in repo_metadata:
                metadata = repo_metadata[repo.name]
                lfs = metadata["lfs"]
                webhooks = metadata["webhooks"]
                logger.debug(
                    f"Using GraphQL data for {repo.name}: LFS={lfs}, Webhooks={webhooks}"
                )
            else:
                # Fallback to REST API if GraphQL data not available
                lfs = has_lfs_objects(repo)
                webhooks = has_webhooks(repo)
                logger.debug(
                    f"Using REST API checks for {repo.name}: LFS={lfs}, Webhooks={webhooks}"
                )

            skip = lfs  # Only skip if LFS (archived already handled above)

            return {
                "org": org_name,
                "name": repo.name,
                "target_name": f"{org_name}_{repo.name}",
                "skip": str(skip),
                "archived": "False",
                "LFS": str(lfs),
                "Webhooks": str(webhooks),
            }
    except Exception as e:
        logger.error(f"Error processing repository '{repo.name}': {e}")
        return None


def write_to_csv(data, filename):
    """
    Write data to CSV file.
    Based on CleanUp.py write_to_csv function.
    """
    if not data:
        logger.warning("No data to write to CSV")
        return

    fieldnames = data[0].keys()

    with open(filename, mode="w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()

        for row in data:
            writer.writerow(row)

    logger.info(f"Data written to {filename}")
    print(f"Data written to {filename}")


def scan_organization(client, org_name):
    """
    Scan a single organization for repositories.
    Based on CleanUp.py OrgRepoList function.
    Returns tuple of (repo_list, scan_success, repo_count, error_message)
    """
    repo_list = []

    try:
        logger.info(f"Scanning organization: {org_name}")
        print(f"\nScanning organization: {org_name}")

        organization = client.get_organization(org_name)
        repos = list(organization.get_repos())

        # Count archived vs active repos for optimization info
        archived_count = sum(1 for repo in repos if repo.archived)
        active_count = len(repos) - archived_count

        logger.info(
            f"Found {len(repos)} repositories in {org_name} ({active_count} active, {archived_count} archived)"
        )
        print(
            f"Found {len(repos)} repositories in {org_name} ({active_count} active, {archived_count} archived)"
        )

        # Fetch LFS and webhook data using GraphQL for better performance
        logger.info(
            f"Pre-fetching LFS and webhook data for {org_name} using GraphQL..."
        )
        repo_metadata = get_repo_metadata_batch(org_name)

        if repo_metadata:
            logger.info(
                f"GraphQL: Successfully fetched metadata for {len(repo_metadata)} repos"
            )
        else:
            logger.warning(
                f"GraphQL metadata fetch failed for {org_name}, falling back to REST API"
            )

        # Process repositories with threading, passing pre-fetched metadata
        with ThreadPoolExecutor(max_workers) as executor:
            futures = {
                executor.submit(process_repo, repo, org_name, repo_metadata): repo
                for repo in repos
            }

            with tqdm(
                total=len(futures), desc=f"Processing {org_name}", unit="repo"
            ) as pbar:
                for future in as_completed(futures):
                    repo = futures[future]
                    try:
                        result = future.result()
                        if result:
                            repo_list.append(result)
                    except Exception as e:
                        logger.error(f"Error processing repository '{repo.name}': {e}")
                    finally:
                        pbar.update(1)

        return repo_list, True, len(repos), None

    except Exception as e:
        error_msg = str(e)
        logger.error(f"Error accessing organization '{org_name}': {error_msg}")
        print(f"Error accessing organization '{org_name}': {error_msg}")
        return [], False, 0, error_msg


def discover_organizations(client):
    """
    Discover all organizations in the enterprise that the user has access to.
    """
    try:
        logger.info("Discovering organizations in enterprise...")
        print("Discovering organizations in enterprise...")

        user = client.get_user()
        orgs = list(user.get_orgs())

        if not orgs:
            logger.warning("No organizations found")
            print("No organizations found")
            return []

        org_names = [org.login for org in orgs]
        logger.info(f"Found {len(org_names)} organizations: {', '.join(org_names)}")
        print(f"Found {len(org_names)} organizations:")
        for org_name in org_names:
            print(f"  - {org_name}")

        return org_names

    except Exception as e:
        logger.error(f"Error discovering organizations: {e}")
        print(f"Error discovering organizations: {e}")
        return []


def scan_enterprise():
    """
    Main function to scan entire enterprise for repositories.
    """
    logger.info("=== Starting Enterprise Scan ===")
    print("=== GitHub Enterprise Repository Scanner ===")

    # Get GitHub client
    client = get_github_client()

    # Discover organizations
    org_names = discover_organizations(client)
    if not org_names:
        return

    # Scan all organizations in parallel
    all_repos = []
    org_summary = []

    print(f"\nScanning {len(org_names)} organizations in parallel...")
    logger.info(f"Starting parallel scan of {len(org_names)} organizations")

    with ThreadPoolExecutor(max_workers=min(len(org_names), 8)) as org_executor:
        # Submit all organization scan jobs
        org_futures = {
            org_executor.submit(scan_organization, client, org_name): org_name
            for org_name in org_names
        }

        # Process completed scans with progress bar
        with tqdm(
            total=len(org_futures), desc="Scanning organizations", unit="org"
        ) as pbar:
            for org_future in as_completed(org_futures):
                org_name = org_futures[org_future]
                try:
                    org_repos, scan_success, repo_count, error_msg = org_future.result()
                    all_repos.extend(org_repos)

                    # Create organization summary
                    org_summary.append(
                        {
                            "org": org_name,
                            "scan_success": str(scan_success),
                            "repo_count": repo_count,
                            "error_message": error_msg if error_msg else "",
                        }
                    )
                    logger.info(
                        f"Completed scan of {org_name}: {repo_count} repos, success: {scan_success}"
                    )
                except Exception as e:
                    logger.error(f"Error in organization scan for '{org_name}': {e}")
                    # Add failed org to summary
                    org_summary.append(
                        {
                            "org": org_name,
                            "scan_success": "False",
                            "repo_count": 0,
                            "error_message": str(e),
                        }
                    )
                finally:
                    pbar.update(1)

    if not all_repos:
        logger.warning("No repositories found across all organizations")
        print("No repositories found across all organizations")
        return

    # Write CSV files
    org_summary_filename = "enterprise_orgs_summary.csv"
    detailed_filename = "enterprise_repos_detailed.csv"

    write_to_csv(org_summary, org_summary_filename)
    write_to_csv(all_repos, detailed_filename)

    # Print summary
    total_repos = len(all_repos)
    skipped_repos = sum(1 for repo in all_repos if repo["skip"] == "True")
    archived_repos = sum(1 for repo in all_repos if repo["archived"] == "True")
    lfs_repos = sum(1 for repo in all_repos if repo["LFS"] == "True")
    webhook_repos = sum(1 for repo in all_repos if repo["Webhooks"] == "True")

    print(f"\n=== Enterprise Scan Summary ===")
    print(f"Organizations scanned: {len(org_names)} (up to 8 in parallel)")
    print(f"Total repositories: {total_repos}")
    print(f"Archived repositories: {archived_repos} (fast-tracked)")
    print(f"Active repositories: {total_repos - archived_repos} (GraphQL optimized)")
    print(f"Repositories with LFS: {lfs_repos} (GraphQL batch)")
    print(f"Repositories with webhooks: {webhook_repos} (GraphQL batch)")
    print(f"Repositories to skip: {skipped_repos}")
    # Count successful vs failed organization scans
    successful_orgs = sum(1 for org in org_summary if org["scan_success"] == "True")
    failed_orgs = len(org_summary) - successful_orgs

    print(f"\nOrganization scan results:")
    print(f"  Successfully scanned: {successful_orgs}")
    print(f"  Failed to scan: {failed_orgs}")

    print(f"\nOutput files:")
    print(f"  Organization summary: {org_summary_filename}")
    print(f"  Detailed repository list: {detailed_filename}")

    logger.info(
        f"Enterprise scan completed. {total_repos} repositories found across {len(org_names)} organizations"
    )


if __name__ == "__main__":
    try:
        scan_enterprise()
    except KeyboardInterrupt:
        logger.info("Scan cancelled by user")
        print("\nScan cancelled by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        print(f"Unexpected error: {e}")
        sys.exit(1)
