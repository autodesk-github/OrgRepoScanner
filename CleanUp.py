# python

import os
import csv
import sys
import subprocess
from github import BadCredentialsException
from dotenv import load_dotenv
from app_auth import (
    get_org_name_from_installation,
    authenticate_github_instance,
)
from concurrent.futures import ThreadPoolExecutor, as_completed
from tqdm import tqdm
import threading
from Webhook_sync import (
    sync_webhooks_from_webhooklist_csv,
)
from ImportCSV import generate_migration_script, run_github_enterprise_importer
from archive_repos import archive_dest_repos
from datetime import datetime

load_dotenv()

# base_url = os.getenv("source_Git")
# app_id = os.getenv("GITHUB_APP_ID")
# private_key_path = "./private-key.pem"
# installation_id = os.getenv("GITHUB_INSTALLATION_ID")

# base_url_des = os.getenv("destination_Git")
# app_id_des = os.getenv("GITHUB_APP_ID_destination")
# private_key_path_des = "./geitest.2025-04-10.private-key.pem"
# installation_id_des = os.getenv("GITHUB_INSTALLATION_ID_destination")


class Source:
    def __init__(self):
        # Get source_Git from env var or use default, ensure no trailing commas
        self.source_git = os.getenv("source_Git")
        self.base_url = os.getenv("source_Git")
        self.app_id = os.getenv("GITHUB_APP_ID")
        self.private_key_path = os.getenv("private_key_path")
        self.installation_id = os.getenv("GITHUB_INSTALLATION_ID")


class Destination:
    def __init__(self):
        # Get Dest_Git from env var or use default, ensure no trailing commas
        self.base_url = os.getenv("destination_Git")
        self.app_id = os.getenv("GITHUB_APP_ID_destination")
        self.private_key_path = os.getenv("private_key_path_destination")
        self.installation_id = os.getenv("GITHUB_INSTALLATION_ID_destination")


source = Source()
destination = Destination()
selected_option = "None"
stored_choices = []
max_workers = min(32, os.cpu_count() + 4)

# Authenticate GitHub instances/cross domain sync
source_client = authenticate_github_instance(
    source.base_url, source.app_id, source.private_key_path, source.installation_id
)

destination_client = authenticate_github_instance(
    destination.base_url,
    destination.app_id,
    destination.private_key_path,
    destination.installation_id,
)


# Load the private key
with open(source.private_key_path, "r") as key_file:
    private_key_source = key_file.read()
with open(destination.private_key_path, "r") as key_file:
    private_key_dest = key_file.read()


def handle_authenticated_clients(source_client):
    """
    Handles operations after successfully authenticating the source GitHub client.

    :param source_client: Authenticated GitHub client for the source.
    """
    print("Source GitHub instance authenticated successfully.")

    # Example usage: Fetch repositories from source
    global org_name_source
    org_name_source = get_org_name_from_installation(
        source.app_id, private_key_source, source.installation_id, source.base_url
    )
    global org_name_dest
    org_name_dest = get_org_name_from_installation(
        destination.app_id,
        private_key_dest,
        destination.installation_id,
        destination.base_url,
    )

    try:
        source_org = source_client.get_organization(org_name_source)
        # print(f"Repositories in source organization '{org_name}':")
        # for repo in source_org.get_repos():
        #     print(f"- {repo.full_name}")
    except Exception as e:
        print(f"Error accessing source organization '{org_name_source}': {e}")

    # Pass the source_client to other functions as needed
    return source_client


def reauthenticate_source_client():
    global source_client
    print("[AUTH] Re-authenticating source client...")
    source_client = authenticate_github_instance(
        source.base_url, source.app_id, source.private_key_path, source.installation_id
    )
    return source_client


def reauthenticate_destination_client():
    global destination_client
    print("[AUTH] Re-authenticating destination client...")
    destination_client = authenticate_github_instance(
        destination.base_url,
        destination.app_id,
        destination.private_key_path,
        destination.installation_id,
    )
    return destination_client


def with_source_reauth(func):
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except BadCredentialsException:
            print("[AUTH] Source credentials expired. Re-authenticating...")
            reauthenticate_source_client()
            return func(*args, **kwargs)

    return wrapper


def with_dest_reauth(func):
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except BadCredentialsException:
            print("[AUTH] Destination credentials expired. Re-authenticating...")
            reauthenticate_destination_client()
            return func(*args, **kwargs)
        except Exception as e:
            if hasattr(e, "status") and e.status == 401:
                print(
                    "[AUTH] 401 Unauthorized. Attempting to re-authenticate destination client..."
                )
                reauthenticate_destination_client()
                return func(*args, **kwargs)
            raise

    return wrapper


# Test for csv file  (yes I am lazy)
def check_file_in_folder(file_name):
    root_folder = os.path.dirname(os.path.abspath(__file__))
    file_path = os.path.join(root_folder, file_name)
    return os.path.isfile(file_path)


# Prompt function for reuse. Pass options in as vars on each request.
def prompt_user_for_choice(options):
    global stored_choices
    print("Please choose an option from the list below:")
    for index, option in enumerate(options, start=1):
        print(f"{index}. {option}")

    while True:
        try:
            choice = int(input("Enter the number of your choice: "))
            if 1 <= choice <= len(options):
                selected_option = options[choice - 1]  # Get the selected option
                stored_choices.append(
                    selected_option
                )  # Store the selected option for access again
                return options[choice - 1]  # Return the selected option on each prompt
            else:
                print("Invalid choice. Please try again.")
        except ValueError:
            print("Invalid input. Please enter a number.")


def has_lfs_objects(repo, lfs_list_filename):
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
        print(f"[ERROR] has_lfs_objects failed for {repo.name}: {e}")
        return False


def has_webhooks(repo, webhook_list_filename):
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


def process_repo(repo, org):
    # print(f"Processing repository: {repo.name}")
    lfs = has_lfs_objects(repo)
    webhooks = has_webhooks(repo)
    skip = repo.archived or lfs  # Efficient: skip is True if either is True
    return {
        "org": org,
        "name": repo.name,
        "traget_name": f"{org}_{repo.name}",
        "skip": str(skip),
        "archived": str(repo.archived),
        "LFS": lfs,
        "Webhooks": webhooks,
    }


def OrgRepoList(
    org, source_client, repo_list_filename, webhook_list_filename, lfs_list_filename
):
    repo_list = []
    try:
        print(f"Fetching repositories for organization '{org}'...")
        organization = source_client.get_organization(org)
        repos = list(organization.get_repos())
        print(f"Found {len(repos)} repositories. Processing...")

        def process_repo_with_filenames(repo, org):
            lfs = has_lfs_objects(repo, lfs_list_filename)
            webhooks = has_webhooks(repo, webhook_list_filename)
            skip = repo.archived or lfs
            return {
                "org": org,
                "name": repo.name,
                "traget_name": f"{org}-{repo.name}",
                "skip": str(skip),
                "archived": str(repo.archived),
                "LFS": lfs,
                "Webhooks": webhooks,
            }

        with ThreadPoolExecutor(max_workers) as executor:
            futures = {
                executor.submit(process_repo_with_filenames, repo, org): repo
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
                        print(f"Error processing repository '{repo.name}': {e}")
                    finally:
                        pbar.update(1)

        write_to_csv(repo_list, repo_list_filename)
        print(f"Repository data has been written to '{repo_list_filename}'.")
        if (
            os.path.isfile(webhook_list_filename)
            and os.path.getsize(webhook_list_filename) > 0
        ):
            print(f"Webhook data has been written to '{webhook_list_filename}'.")
        if os.path.isfile(lfs_list_filename) and os.path.getsize(lfs_list_filename) > 0:
            print(
                f"LFS Repos Detected. Repos listed in '{lfs_list_filename}' will need to be migrated manually."
            )
    except Exception as e:
        print(f"Error accessing organization '{org}': {e}")

    return repo_list


def write_to_csv(data, filename):
    """
    Writes the given data to a CSV file.

    :param data: List of dictionaries or list of tuples to write to CSV.
    :param filename: The name of the CSV file to write to.
    """
    # Check if data is not empty
    # if not data:
    #     print("No data to write.")
    #     return

    # Determine the fieldnames for the CSV
    if isinstance(data[0], dict):
        fieldnames = data[0].keys()  # Use keys from the first dictionary
    elif isinstance(data[0], tuple):
        fieldnames = range(len(data[0]))  # Use index numbers for tuples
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

    # print(f"\nData written to {filename} successfully.")


def extract_column_from_csv(file_path, column_name):
    """
    Extracts a specific column from a CSV file and returns it as a list.

    :param file_path: Path to the CSV file.
    :param column_name: The name of the column to extract.
    :return: A list containing the values from the specified column.
    """
    columns_data = {
        column: [] for column in column_names
    }  # Initialize dictionary for columns
    try:
        with open(file_path, mode="r") as csv_file:
            reader = csv.DictReader(
                csv_file
            )  # Use DictReader to access columns by name
            for row in reader:
                for column in column_names:
                    if column in row:
                        columns_data[column].append(
                            row[column]
                        )  # Append the value to the respective list
                    else:
                        print(f"Column '{column}' not found in the CSV file.")
                        break
    except FileNotFoundError:
        print(f"File '{file_path}' not found.")
    except Exception as e:
        print(f"An error occurred: {e}")
    return columns_data


# test case for extract csv
# # Example usage
# file_path = "/Users/hughesc/work/MigrationScripts/repoList.csv"
# column_names = ["name"]
# # column_names = ["name"]
# repo_data = extract_column_from_csv(file_path, column_names)
# repo_names = repo_data["name"]
# print(repo_names)


# Can be swapped out for when the script is hot.
def archive_repos(org, repo_names, source_client):
    """
    Archives all repositories in the provided repo_names list for the given organization.

    :param org: The name of the organization.
    :param repo_names: A list of repository names to process.
    :param source_client: Authenticated GitHub client for the source instance.
    """
    if not repo_names:
        print("No repositories found to process.")
        return

    try:
        organization = source_client.get_organization(org)
        for repo_name in repo_names:
            try:
                print(f"Fetching repository '{repo_name}'...")
                repo = organization.get_repo(repo_name)

                if not repo.archived:  # Check if the repository is already archived
                    print(f"Archiving repository '{repo_name}'...")
                    repo.edit(archived=True)  # Archive the repository
                    print(f"Repository '{repo_name}' archived successfully.")
                else:
                    print(f"Repository '{repo_name}' is already archived.")
            except Exception as e:
                print(f"Error archiving repository '{repo_name}': {e}")
    except Exception as e:
        print(f"Error accessing organization '{org}': {e}")


# CAREFULL not called yet waiting for the script to be hot
def delete_repos(org, dry_run=False, keyword=None):
    """
    Deletes repositories in the specified destination organization that match the given keyword.
    If no keyword is provided, prompts for one.

    :param org: The name of the organization.
    :param dry_run: If True, only print what would be deleted.
    :param keyword: Optional keyword to filter repositories by name.
    """
    if keyword is None:
        keyword = input(
            "Enter target keyword (required to filter repositories for deletion): "
        ).strip()
        if not keyword:
            print("A keyword is required to proceed. Exiting delete operation.")
            return
    try:
        organization = destination_client.get_organization(org)
        repos = list(organization.get_repos())
        if not repos:
            print("No repositories found to process.")
            return
        for repo in repos:
            repo_name = repo.name
            if keyword.lower() not in repo_name.lower():
                print(
                    f"Skipping repository '{repo_name}' (does not contain keyword '{keyword}')."
                )
                continue
            try:
                print(f"Fetching repository '{repo_name}'...")
                if dry_run:
                    print(f"[DRY RUN] Repository '{repo_name}' would be deleted.")
                else:
                    print(f"Deleting repository '{repo_name}'...")
                    repo.delete()  # Delete the repository
                    print(f"Repository '{repo_name}' deleted successfully.")
            except Exception as e:
                print(f"Error deleting repository '{repo_name}': {e}")
    except Exception as e:
        print(f"Error accessing organization '{org}': {e}")


def github_import_functions(function_name):
    """
    Execute a function by name.

    Args:
        function_name (str): The name of the function to execute
    """
    # Map function names to actual functions
    # global function_map
    # function_map = {
    #     "OrgRepoList": OrgRepoList(stored_choices[0]),  # Default to "github" org or modify as needed
    #     "OrgRepoList": OrgRepoList(stored_choices[0]),  # Default to "github" org or modify as needed
    #     "OrgRepoList": OrgRepoList(stored_choices[0])  # Default to "github" org or modify as needed
    # }

    try:
        # Look up the function in our map
        if function_name in function_map:
            # Execute the function
            function_map[function_name]()
        else:
            print(f"Error: Function '{function_name}' not found.")
            print("Available functions: " + ", ".join(function_map.keys()))
    except Exception as e:
        print(f"Error executing function '{function_name}': {e}")


def list_destination_repos(destination_client, repolist_csv_path):
    """
    Fetches repos from the destination org, compares with the repoList CSV,
    and prints any missing repos (checks both 'traget_name' and 'name', including partial matches).
    """
    # Get org name from destination_client
    try:
        org_name = get_org_name_from_installation(
            destination.app_id,
            open(destination.private_key_path).read(),
            destination.installation_id,
            destination.base_url,
        )
        organization = destination_client.get_organization(org_name)
        dest_repos = [repo.name for repo in organization.get_repos()]
    except Exception as e:
        print(f"Error fetching destination repos: {e}")
        return

    # Load repoList CSV traget_name and name columns
    with open(repolist_csv_path, newline="", encoding="utf-8") as csvfile:
        reader = csv.DictReader(csvfile)
        repo_names = set()
        traget_names = set()
        for row in reader:
            repo_names.add(row["name"].lower())
            traget_names.add(row["traget_name"].lower())

    # Normalize destination repo names
    dest_repo_names = set([repo.lower() for repo in dest_repos])

    # Find missing traget_names and names (full and partial)
    missing_repos = set()
    for traget in traget_names:
        if traget not in dest_repo_names:
            partial = any(traget in dest for dest in dest_repo_names)
            if not partial:
                missing_repos.add(traget)

    for name in repo_names:
        if name not in dest_repo_names:
            partial = any(name in dest for dest in dest_repo_names)
            if not partial:
                missing_repos.add(name)

    if missing_repos:
        print("Missing destination repos (no full or partial match):")
        for repo in missing_repos:
            print(f"  - {repo}")
    else:
        print("All repos from repoList CSV are present in the destination.")


# Example usage:
# destination_repos = ["github-solutions_arc-demo", "github-solutions_create-github-app-token", ...]
# list_destination_repos(destination_repos, "repoList_2025-06-04.csv")


def exit():
    sys.exit()
    print("Exiting script.")


# Example for repoList.csv
repo_list_filename = f"repoList.csv"
webhook_list_filename = f"WebhookList.csv"
lfs_list_filename = f"LFSList.csv"

if source_client:
    # Pass the source_client to handle_authenticated_clients
    source_client = handle_authenticated_clients(source_client)

    # Check for an existing CSV file
    file_to_check = repo_list_filename
    webhook_csv = webhook_list_filename
    repo_names = []

    if check_file_in_folder(file_to_check):
        column_names = ["name"]
        repo_data = extract_column_from_csv(file_to_check, column_names)
        repo_names = repo_data["name"]
        print(f"\nCSV found resuming previous session")

    # Define the function map, passing source_client to all functions
    function_map = {
        "CreateOrgRepoList": with_source_reauth(
            lambda: OrgRepoList(
                org_name_source,
                source_client,
                repo_list_filename,
                webhook_list_filename,
                lfs_list_filename,
            )
        ),
        "ConvertForGEI": lambda: generate_migration_script(
            file_to_check, org_name_source, org_name_dest, source.base_url
        ),
        "Migrate": lambda: run_github_enterprise_importer(
            migrate_script_path="migrate.ps1"
        ),
        "TestDestList": with_dest_reauth(
            lambda: list_destination_repos(destination_client, repo_list_filename)
        ),
        "WebhookSync": with_source_reauth(
            lambda: sync_webhooks_from_webhooklist_csv(
                webhook_csv,
                source_client,
                destination_client,
                org_name_source,
                org_name_dest,
            )
        ),
        "ArchiveSourceRepoList": with_source_reauth(
            lambda: archive_repos(org_name_source, repo_names, source_client)
        ),
        "ArchiveDestRepoList": with_dest_reauth(
            lambda: archive_dest_repos(org_name_dest, destination_client)
        ),
        "DeleteDestRepoList": with_dest_reauth(lambda: delete_repos(org_name_dest)),
        "Exit": exit,
    }

    # Main loop for user interaction
    while True:
        print(f"\nWhat do you want to do?")
        selected_function_list = prompt_user_for_choice(list(function_map.keys()))
        github_import_functions(selected_function_list)
        print("\nAction completed. Returning to the main menu...")
else:
    print(
        "\nYou will need to address the above error before you can continue to use this script"
    )
