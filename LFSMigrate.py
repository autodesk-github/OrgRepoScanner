import os
import subprocess


def handle_authenticated_clients(source_client, destination_client):
    """
    Handles operations after successfully authenticating source and destination GitHub clients.

    :param source_client: Authenticated GitHub client for the source.
    :param destination_client: Authenticated GitHub client for the destination.
    """
    print("Source and destination GitHub instances authenticated successfully.")

    # Example usage: Fetch repositories from source
    org_name = input("Enter the source organization name: ")
    try:
        source_org = source_client.get_organization(org_name)
        print(f"Repositories in source organization '{org_name}':")
        for repo in source_org.get_repos():
            print(f"- {repo.full_name}")
    except Exception as e:
        print(f"Error accessing source organization '{org_name}': {e}")

    # Example usage: Fetch repositories from destination
    dest_org_name = input("Enter the destination organization name: ")
    try:
        dest_org = destination_client.get_organization(dest_org_name)
        print(f"Repositories in destination organization '{dest_org_name}':")
        for repo in dest_org.get_repos():
            print(f"- {repo.full_name}")
    except Exception as e:
        print(f"Error accessing destination organization '{dest_org_name}': {e}")


def is_git_lfs_installed():
    """
    Checks if Git LFS is installed on the system.

    :return: True if Git LFS is installed, False otherwise.
    """
    try:
        subprocess.run(
            ["git", "lfs", "version"],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        return True
    except FileNotFoundError:
        return False
    except subprocess.CalledProcessError:
        return False


def move_lfs_files(source_repo_url, target_repo_url, local_dir="temp_repo"):
    """
    Moves LFS files from one repository to another.

    :param source_repo_url: The HTTPS URL of the source repository.
    :param target_repo_url: The HTTPS URL of the target repository.
    :param local_dir: The local directory to clone the repositories into (default: "temp_repo").
    """
    # Check if Git LFS is installed
    if not is_git_lfs_installed():
        print(
            "Git LFS is not installed. Please install Git LFS before running this script."
        )
        print("Visit https://git-lfs.github.com/ for installation instructions.")
        return

    try:
        # Step 1: Clone the source repository
        print(f"Cloning source repository: {source_repo_url}")
        subprocess.run(
            ["git", "clone", "--mirror", source_repo_url, local_dir], check=True
        )

        # Step 2: Fetch LFS files from the source repository
        print("Fetching LFS files from the source repository...")
        subprocess.run(["git", "lfs", "fetch", "--all"], cwd=local_dir, check=True)

        # Step 3: Add the target repository as a remote
        print(f"Adding target repository: {target_repo_url}")
        subprocess.run(
            ["git", "remote", "add", "target", target_repo_url],
            cwd=local_dir,
            check=True,
        )

        # Step 4: Push LFS files to the target repository
        print("Pushing LFS files to the target repository...")
        subprocess.run(
            ["git", "lfs", "push", "target", "--all"], cwd=local_dir, check=True
        )

        # Step 5: Push all branches and tags to the target repository
        print("Pushing all branches and tags to the target repository...")
        subprocess.run(["git", "push", "target", "--mirror"], cwd=local_dir, check=True)

        print("LFS files successfully moved from source to target repository.")

    except subprocess.CalledProcessError as e:
        print(f"Error during Git operation: {e}")
    finally:
        # Clean up the local directory
        if os.path.exists(local_dir):
            print(f"Cleaning up local directory: {local_dir}")
            subprocess.run(["rm", "-rf", local_dir], check=True)
