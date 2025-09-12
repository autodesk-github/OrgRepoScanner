function_map = { "OrgRepoList": lambda: OrgRepoList(stored_choices[0]) if stored_choices else None }
# Call orgsList and get the first organization if the list is not empty
org_list = orgsList()
if org_list:
    # Print available organizations for reference
    print("\nAvailable organizations:")
    for i, (name, login) in enumerate(org_list, 1):
        print(f"{i}. {name} (login: {login})")
    
    # Use the login (second item in tuple) of the first organization
    org_name, org_login = org_list[0]
    print(f"\nUsing organization: {org_name} with login: {org_login}")
    orgd = org_login
else:
    print("No organizations found")
    exit(1)
def OrgRepoList(org):
    try:
        # Get organization object using the login/slug
        org_obj = g.get_organization(org)
        
        # Get all repositories for this organization
        for repo in org_obj.get_repos(sort='full_name'):
            print(f'{org_obj.name},{repo.name},{repo.archived}')
    except Exception as e:
        print(f"\nError accessing organization '{org}': {e}")
        
        # If 404 error, print available organizations to help debug
        if "404" in str(e):
            print("\nOrganization not found. Here are the available organizations and their login IDs:")
            for i, (name, login) in enumerate(orgsList(), 1):
                print(f"{i}. {name} (login: {login})")
            print("\nMake sure you're using the login ID (second value) when making API calls.")
