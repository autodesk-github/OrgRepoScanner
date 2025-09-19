#!/usr/bin/env python3
"""
Enterprise repository scanner - scans all organizations in a GitHub Enterprise
and exports repository data to CSV files.

Based on base.py OrgRepoList function - matches CSV format and REST API usage exactly.
Uses .env configuration and PyGithub exclusively.
"""

import os
import csv
import sys
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from dotenv import load_dotenv
from github import Github, Auth, BadCredentialsException
from tqdm import tqdm
from datetime import datetime
import requests
import base64

# Load environment variables
load_dotenv()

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


class EnterpriseConfig:
    """Configuration from environment variables."""

    def __init__(self):
        # GitHub instance settings
        self.base_url = os.getenv("source_Git")

        # Only PAT authentication is supported

        # PAT authentication
        self.pat_token = (
            os.getenv("GH_SOURCE_PAT")
            or os.getenv("GITHUB_TOKEN")
            or os.getenv("GH_PAT")
            or os.getenv("GITHUB_PAT")
        )

        # Enterprise name
        self.enterprise_name = os.getenv("SOURCE_ENT_NAME")

        # Threading
        self.max_workers = min(32, os.cpu_count() + 4)

        # Validate configuration
        self._validate_config()

    def _validate_config(self):
        """Validate that required environment variables are set."""
        # Check if we have PAT authentication
        if not self.pat_token:
            raise ValueError(
                "No PAT token configured. Please set one of: GH_SOURCE_PAT, GITHUB_TOKEN, GH_PAT, or GITHUB_PAT"
            )

        # Check if enterprise name is provided (required for enterprise scanning)
        if not self.enterprise_name:
            raise ValueError(
                "SOURCE_ENT_NAME is required for enterprise scanning. Please set this environment variable."
            )

        logger.info("Using PAT authentication")
        logger.info(f"Enterprise name: {self.enterprise_name}")


def authenticate_github_client(config):
    """Create authenticated GitHub client using PAT authentication."""
    logger.info("Authenticating with PAT...")
    auth = Auth.Token(config.pat_token)
    if config.base_url and config.base_url != "https://github.com":
        return Github(auth=auth, base_url=config.base_url)
    else:
        return Github(auth=auth)


def write_to_csv(data, filename):
    """
    Write data to CSV file - matches base.py write_to_csv function exactly.
    """
    if not data:
        logger.warning("No data to write to CSV")
        return

    # Determine the fieldnames for the CSV
    if isinstance(data[0], dict):
        fieldnames = data[0].keys()
    elif isinstance(data[0], tuple):
        fieldnames = range(len(data[0]))
    else:
        raise ValueError("Data must be a list of dictionaries or tuples.")

    # Write to CSV
    with open(filename, mode="w", newline="", encoding="utf-8") as file:
        writer = (
            csv.DictWriter(file, fieldnames=fieldnames)
            if isinstance(data[0], dict)
            else csv.writer(file)
        )

        # Write the header
        if isinstance(data[0], dict):
            writer.writeheader()

        # Write the data
        for row in data:
            writer.writerow(row) if isinstance(data[0], dict) else writer.writerow(row)

    logger.info(f"Data written to {filename}")


def has_lfs_objects(repo, lfs_list_filename):
    """
    Check if repository uses Git LFS - matches base.py has_lfs_objects function exactly.
    """
    try:
        try:
            gitattributes = repo.get_contents(".gitattributes")
        except Exception:
            return False

        content = gitattributes.decoded_content.decode("utf-8")
        for line in content.splitlines():
            if "filter=lfs" in line:
                file_exists = os.path.isfile(lfs_list_filename)
                with open(lfs_list_filename, "a", newline="", encoding="utf-8") as f:
                    writer = csv.DictWriter(f, fieldnames=["Repository"])
                    if not file_exists:
                        writer.writeheader()
                    writer.writerow({"Repository": repo.name})
                return True
        return False
    except Exception as e:
        logger.error(f"[ERROR] has_lfs_objects failed for {repo.name}: {e}")
        return False


def has_lfs_objects_rest(org, repo_name, config):
    """
    Check if repository uses Git LFS - uses REST API to check .gitattributes
    """
    headers = {
        "Authorization": f"Bearer {config.pat_token}",
        "Accept": "application/vnd.github+json",
    }
    url = f"{config.base_url.rstrip('/')}/api/v3/repos/{org}/{repo_name}/contents/.gitattributes"
    resp = requests.get(url, headers=headers)
    if resp.status_code == 200:
        content = resp.json().get("content", "")
        decoded = base64.b64decode(content).decode("utf-8")
        return "filter=lfs" in decoded
    return False


def has_webhooks(repo, webhook_list_filename):
    """
    Check if repository has webhooks - matches base.py has_webhooks function exactly.
    """
    webhook_data = []
    try:
        webhooks = repo.get_hooks()
        if webhooks.totalCount > 0:
            for hook in webhooks:
                webhook_data.append(
                    {
                        "Repository": repo.name,
                        "Webhook ID": hook.id,
                        "URL": hook.config.get("url", "N/A"),
                        "Events": ", ".join(hook.events),
                        "Active": hook.active,
                    }
                )
            file_exists = os.path.isfile(webhook_list_filename)
            with open(webhook_list_filename, "a", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(
                    f,
                    fieldnames=["Repository", "Webhook ID", "URL", "Events", "Active"],
                )
                if not file_exists:
                    writer.writeheader()
                for row in webhook_data:
                    writer.writerow(row)
            return True
        else:
            return False
    except Exception:
        return False


def has_webhooks_rest(org, repo_name, config):
    """
    Check if repository has webhooks - uses REST API to list webhooks
    """
    headers = {
        "Authorization": f"Bearer {config.pat_token}",
        "Accept": "application/vnd.github+json",
    }
    url = f"{config.base_url.rstrip('/')}/api/v3/repos/{org}/{repo_name}/hooks"
    resp = requests.get(url, headers=headers)
    if resp.status_code == 200:
        hooks = resp.json()
        return len(hooks) > 0
    return False


def get_user_orgs(config):
    """
    Get organizations for the authenticated user.
    """
    headers = {
        "Authorization": f"Bearer {config.pat_token}",
        "Accept": "application/vnd.github+json",
    }
    url = f"{config.base_url.rstrip('/')}/api/v3/user/orgs"
    orgs = []
    page = 1
    per_page = 100
    while True:
        params = {"per_page": per_page, "page": page}
        resp = requests.get(url, headers=headers, params=params)
        if resp.status_code != 200:
            print(f"Error fetching orgs: {resp.status_code} {resp.text}")
            break
        batch = resp.json()
        if not batch:
            break
        orgs.extend([org["login"] for org in batch if "login" in org])
        if len(batch) < per_page:
            break
        page += 1
    return orgs


def get_org_repos(org_name, config):
    """
    Get repositories for an organization.
    """
    headers = {
        "Authorization": f"Bearer {config.pat_token}",
        "Accept": "application/vnd.github+json",
    }
    url = f"{config.base_url.rstrip('/')}/api/v3/orgs/{org_name}/repos"
    repos = []
    page = 1
    per_page = 100
    while True:
        params = {"per_page": per_page, "page": page}
        resp = requests.get(url, headers=headers, params=params)
        if resp.status_code != 200:
            print(
                f"Error fetching repos for {org_name}: {resp.status_code} {resp.text}"
            )
            break
        batch = resp.json()
        if not batch:
            break
        repos.extend(batch)
        if len(batch) < per_page:
            break
        page += 1
    return repos


def scan_organization(
    client,
    org_name,
    repo_list_filename,
    webhook_list_filename,
    lfs_list_filename,
    max_workers,
    config,  # <-- add this argument
):
    """
    Scan a single organization using REST API for repo listing.
    """
    repo_list = []
    try:
        logger.info(
            f"Fetching repositories for organization '{org_name}' (REST API)..."
        )
        print(f"Fetching repositories for organization '{org_name}' (REST API)...")

        # Use REST API to get repos
        repos = get_org_repos(org_name.strip(), config)
        logger.info(f"Found {len(repos)} repositories. Processing...")
        print(f"Found {len(repos)} repositories. Processing...")

        def process_repo_with_filenames(repo, org, config):
            repo_name = repo["name"]
            archived = repo.get("archived", False)
            lfs = has_lfs_objects_rest(org, repo_name, config)
            webhooks = has_webhooks_rest(org, repo_name, config)
            skip = archived or lfs
            return {
                "org": org,
                "name": repo_name,
                "traget_name": f"{org}-{repo_name}",
                "skip": str(skip),
                "archived": str(archived),
                "LFS": lfs,
                "Webhooks": webhooks,
            }

        with ThreadPoolExecutor(max_workers) as executor:
            futures = {
                executor.submit(
                    process_repo_with_filenames, repo, org_name, config
                ): repo
                for repo in repos
            }

            with tqdm(
                total=len(futures), desc="Processing repositories", unit="repo"
            ) as pbar:
                for future in as_completed(futures):
                    repo = futures[future]
                    try:
                        result = future.result()
                        if result:
                            repo_list.append(result)
                    except Exception as e:
                        logger.error(
                            f"Error processing repository '{repo['name']}': {e}"
                        )
                        print(f"Error processing repository '{repo['name']}': {e}")
                    finally:
                        pbar.update(1)

        write_to_csv(repo_list, repo_list_filename)
        logger.info(f"Repository data has been written to '{repo_list_filename}'.")
        print(f"Repository data has been written to '{repo_list_filename}'.")

    except Exception as e:
        error_msg = (
            str(e)
            if str(e)
            else f"Unknown error accessing organization (Exception type: {type(e).__name__})"
        )
        logger.error(f"Error accessing organization '{org_name}': {error_msg}")
        print(f"Error accessing organization '{org_name}': {error_msg}")

    return repo_list


def scan_enterprise():
    """
    Main function to scan entire enterprise for repositories.
    """
    logger.info("=== Starting Enterprise Scan ===")
    print("=== GitHub Enterprise Repository Scanner ===")

    # Initialize configuration
    try:
        config = EnterpriseConfig()
    except ValueError as e:
        logger.error(f"Configuration error: {e}")
        print(f"Configuration error: {e}")
        return

    # Authenticate GitHub client
    try:
        client = authenticate_github_client(config)
        logger.info("Successfully authenticated")
        print("Successfully authenticated")
    except Exception as e:
        logger.error(f"Authentication failed: {e}")
        print(f"Authentication failed: {e}")
        return

    # Discover organizations
    org_names = get_user_orgs(config)
    if not org_names:
        logger.error("No organizations found to scan")
        print("No organizations found to scan")
        return

    # DEBUG: Limit to first organization only
    # org_names = org_names[:1]

    # Setup CSV filenames with timestamp
    timestamp = datetime.now().strftime("%Y-%m-%d")
    repo_list_filename = f"enterprise_repos_detailed_{timestamp}.csv"
    webhook_list_filename = f"enterprise_webhooks_{timestamp}.csv"
    lfs_list_filename = f"enterprise_lfs_{timestamp}.csv"
    org_summary_filename = f"enterprise_orgs_summary_{timestamp}.csv"

    # Scan all organizations in parallel
    all_repos = []
    org_summary = []

    print(f"\nScanning {len(org_names)} organizations...")
    logger.info(f"Starting scan of {len(org_names)} organizations")

    def org_scan_task(org_name):
        try:
            org_repo_filename = f"temp_{org_name}_{timestamp}.csv"
            org_webhook_filename = f"temp_webhooks_{org_name}_{timestamp}.csv"
            org_lfs_filename = f"temp_lfs_{org_name}_{timestamp}.csv"
            org_repos = scan_organization(
                client,
                org_name,
                org_repo_filename,
                org_webhook_filename,
                org_lfs_filename,
                config.max_workers,
                config,  # <-- pass config here
            )
            repo_count = len(org_repos)
            org_summary_item = {
                "org": org_name,
                "scan_success": "True",
                "repo_count": repo_count,
                "error_message": "",
            }
            # Clean up temp files
            for temp_file in [
                org_repo_filename,
                org_webhook_filename,
                org_lfs_filename,
            ]:
                if os.path.exists(temp_file):
                    os.remove(temp_file)
            return org_repos, org_summary_item
        except Exception as e:
            org_summary_item = {
                "org": org_name,
                "scan_success": "False",
                "repo_count": 0,
                "error_message": str(e),
            }
            return [], org_summary_item

    with ThreadPoolExecutor(config.max_workers) as executor:
        futures = {
            executor.submit(org_scan_task, org_name): org_name for org_name in org_names
        }
        with tqdm(
            total=len(futures), desc="Scanning organizations", unit="org"
        ) as pbar:
            for future in as_completed(futures):
                org_name = futures[future]
                try:
                    org_repos, org_summary_item = future.result()
                    all_repos.extend(org_repos)
                    org_summary.append(org_summary_item)
                except Exception as e:
                    logger.error(f"Error in organization scan for '{org_name}': {e}")
                    print(f"Error scanning organization '{org_name}': {e}")
                finally:
                    pbar.update(1)

    if not all_repos:
        logger.warning("No repositories found across all organizations")
        print("No repositories found across all organizations")
        return

    # Write consolidated CSV files
    write_to_csv(org_summary, org_summary_filename)
    write_to_csv(all_repos, repo_list_filename)

    # Print summary (filter out None values first)
    valid_repos = [repo for repo in all_repos if repo is not None]
    total_repos = len(valid_repos)
    skipped_repos = sum(1 for repo in valid_repos if repo.get("skip") == "True")
    archived_repos = sum(1 for repo in valid_repos if repo.get("archived") == "True")
    lfs_repos = sum(1 for repo in valid_repos if repo.get("LFS") == True)
    webhook_repos = sum(1 for repo in valid_repos if repo.get("Webhooks") == True)

    print(f"\n=== Enterprise Scan Summary ===")
    print(f"Organizations scanned: {len(org_names)}")
    print(f"Total repositories: {total_repos}")
    print(f"Archived repositories: {archived_repos}")
    print(f"Active repositories: {total_repos - archived_repos}")
    print(f"Repositories with LFS: {lfs_repos}")
    print(f"Repositories with webhooks: {webhook_repos}")
    print(f"Repositories to skip: {skipped_repos}")

    # Count successful vs failed organization scans
    successful_orgs = sum(1 for org in org_summary if org["scan_success"] == "True")
    failed_orgs = len(org_summary) - successful_orgs

    print(f"\nOrganization scan results:")
    print(f"  Successfully scanned: {successful_orgs}")
    print(f"  Failed to scan: {failed_orgs}")

    print(f"\nOutput files:")
    print(f"  Organization summary: {org_summary_filename}")
    print(f"  Detailed repository list: {repo_list_filename}")
    if (
        os.path.exists(webhook_list_filename)
        and os.path.getsize(webhook_list_filename) > 0
    ):
        print(f"  Webhook data: {webhook_list_filename}")
    if os.path.exists(lfs_list_filename) and os.path.getsize(lfs_list_filename) > 0:
        print(f"  LFS repositories: {lfs_list_filename}")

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
