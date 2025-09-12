import csv
import traceback
from app_auth import get_github_client, get_org_name_from_installation
from dotenv import load_dotenv
import os

load_dotenv()


def sync_webhooks_from_webhooklist_csv(
    csv_file_path, source_client, destination_client, source_org_name, org_name_dest
):
    """
    Reads source repository details from WebhookList.csv and syncs all webhooks
    to dynamically created destination repositories.
    Skips any repo that is marked as 'skip=True' in repoList.csv.
    """
    import os

    repo_list_path = os.path.join(os.path.dirname(csv_file_path), "repoList.csv")
    skip_repos = set()
    # Build set of repos to skip from repoList.csv
    if os.path.isfile(repo_list_path):
        with open(repo_list_path, mode="r", encoding="utf-8") as repo_file:
            repo_reader = csv.DictReader(repo_file)
            for row in repo_reader:
                if row.get("skip", "").lower() == "true":
                    skip_repos.add(row["name"])
    else:
        print(
            f"[WARN] repoList.csv not found at {repo_list_path}. No skip filtering will be applied."
        )

    try:
        # Open the CSV file
        with open(csv_file_path, mode="r") as csv_file:
            csv_reader = csv.DictReader(csv_file)

            for row in csv_reader:
                source_repo_name = row["Repository"]
                if source_repo_name in skip_repos:
                    print(
                        f"[INFO] Skipping webhook sync for repo '{source_repo_name}' (skip=True in repoList.csv)"
                    )
                    continue
                try:
                    # Get the source repository
                    source_org = source_client.get_organization(source_org_name)
                    source_repo = source_org.get_repo(source_repo_name)
                except Exception as e:
                    print(
                        f"[ERROR] Could not access source repo '{source_org_name}/{source_repo_name}': {e}"
                    )
                    traceback.print_exc()
                    continue

                # Construct the destination repository name
                destination_repo_name = (
                    f"{org_name_dest}/{source_org_name}-{source_repo_name}"
                )

                # Retrieve or create the destination repository
                try:
                    destination_repo = destination_client.get_repo(
                        destination_repo_name
                    )
                    print(
                        f"Destination repository '{destination_repo_name}' exists. Proceeding with webhook sync."
                    )

                    # Sync webhooks from the source repository to the destination repository
                    sync_webhooks_between_instances(source_repo, destination_repo)

                except Exception as e:
                    print(
                        f"[ERROR] Destination repository '{destination_repo_name}' does not exist or could not be accessed: {e}"
                    )
                    traceback.print_exc()
                    continue

    except Exception as e:
        print(f"[FATAL] Error reading from CSV or syncing webhooks: {e}")
        traceback.print_exc()


def sync_webhooks_between_instances(source_repo, destination_repo, dry_run=True):
    """
    Syncs all webhooks from the source repository to the destination repository.

    :param source_repo: The source repository object (from PyGithub).
    :param destination_repo: The destination repository object (from PyGithub).
    :param dry_run: If True, simulate the syncing process without making changes.
    """
    try:
        # Get all webhooks from the source repository
        source_hooks = source_repo.get_hooks()
        print(
            f"Found {source_hooks.totalCount} webhook(s) in source repository '{source_repo.name}'."
        )

        for hook in source_hooks:
            # Extract webhook configuration
            config = hook.config
            url = config.get("url")
            content_type = config.get("content_type", "json")
            secret = config.get("secret", None)
            insecure_ssl = config.get("insecure_ssl", "0")

            # Extract webhook events
            events = hook.events
            active = hook.active

            try:
                if dry_run:
                    # Simulate the webhook creation
                    print(
                        f"[Dry Run] Would sync webhook to destination repository '{destination_repo.name}':"
                    )
                    print(f"  URL: {url}")
                    print(f"  Content Type: {content_type}")
                    print(f"  Events: {events}")
                    print(f"  Active: {active}")
                else:
                    # Create the webhook in the destination repository
                    print(
                        f"Syncing webhook to destination repository '{destination_repo.name}': {url}"
                    )
                    destination_repo.create_hook(
                        name="web",
                        config={
                            "url": url,
                            "content_type": content_type,
                            "secret": secret,
                            "insecure_ssl": insecure_ssl,
                        },
                        events=events,
                        active=active,
                    )
            except Exception as e:
                print(
                    f"[ERROR] Failed to sync webhook '{url}' for repo '{source_repo.name}' to '{destination_repo.name}': {e}"
                )
                traceback.print_exc()
                continue
        if dry_run:
            print(
                f"[Dry Run] Successfully simulated syncing all webhooks from '{source_repo.name}' to '{destination_repo.name}'."
            )
        else:
            print(
                f"Successfully synced all webhooks from '{source_repo.name}' to '{destination_repo.name}'."
            )
    except Exception as e:
        print(
            f"[ERROR] Error syncing webhooks for repo '{source_repo.name}' to '{destination_repo.name}': {e}"
        )
        traceback.print_exc()
