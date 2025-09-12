def archive_dest_repos(org, destination_client, keyword=None):
    """
    Archives repositories in the specified destination organization that match the given keyword.

    :param org: The name of the organization.
    :param destination_client: Authenticated GitHub client for the destination instance.
    :param keyword: Optional keyword to filter repositories by name.
    """

    # Prompt the user for a keyword if not provided
    while not keyword:
        keyword = input(
            "Enter a keyword to filter repositories for archiving (required): "
        ).strip()
        if not keyword:
            print("A keyword is required to proceed. Please try again.")

    try:
        print(f"[DEBUG] Attempting to access organization: {org}")
        organization = destination_client.get_organization(org)
        repos = list(organization.get_repos())
        print(f"[DEBUG] Found {len(repos)} repos in destination org '{org}'")
        for repo in repos:
            repo_name = repo.name
            # Check if the repository name contains the keyword (if provided)
            if keyword and keyword.lower() not in repo_name.lower():
                print(
                    f"Skipping repository '{repo_name}' (does not contain keyword '{keyword}')."
                )
                continue

            try:
                print(f"Fetching repository '{repo_name}'...")
                print(f"[DEBUG] Repo '{repo_name}' archived status: {repo.archived}")

                if not repo.archived:  # Check if the repository is already archived
                    print(f"Archiving repository '{repo_name}'...")
                    result = repo.edit(archived=True)
                    print(f"[DEBUG] repo.edit(archived=True) result: {result}")
                    print(f"Repository '{repo_name}' archived successfully.")
                else:
                    print(f"Repository '{repo_name}' is already archived.")
            except Exception as e:
                print(f"Error archiving repository '{repo_name}': {e}")
    except Exception as e:
        print(f"Error accessing organization '{org}': {e}")
