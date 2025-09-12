import os
import traceback
from github import Github, BadCredentialsException
from dotenv import load_dotenv
from app_auth import get_github_client, get_installation_details

load_dotenv()


class Config:
    def __init__(self):
        self.source_Git = os.getenv("source_Git")
        self.app_id = os.getenv("GITHUB_APP_ID")
        self.private_key_path = "./private-key.pem"
        self.installation_id = os.getenv("GITHUB_INSTALLATION_ID")


config = Config()
selected_option = "None"
stored_choices = []
max_workers = min(32, os.cpu_count() + 4)

# Load the private key
with open(config.private_key_path, "r") as key_file:
    private_key = key_file.read()


# Test GitHub App authentication
def test_github_app_auth():
    try:
        g = get_github_client(
            config.app_id,
            private_key,
            config.installation_id,
            base_url=config.source_Git,
        )

        # Verify access by checking the rate limit
        rate_limit = g.get_rate_limit()
        print(f"Rate limit: {rate_limit.core.remaining}/{rate_limit.core.limit}")

        # Get installation details
        installation = get_installation_details(
            config.app_id,
            private_key,
            config.installation_id,
            base_url=config.source_Git,
        )
        account_login = installation.account.login
        account_type = installation.account.type
        print(f"Authenticated as: {account_login} ({account_type})")

        # # List repositories the app has access to
        # repos = installation.get_repos()
        # print("Repositories accessible by the app:")
        # for repo in repos:
        #     print(f"- {repo.full_name}")

        return (
            g,
            account_login,
            account_type,
        )  # Return the GitHub client and account details
    except BadCredentialsException:
        print(
            "Invalid credentials. Please check your app ID, private key, and installation ID."
        )
        return None, None, None
    except Exception as e:
        print("An error occurred:")
        print(e)
        traceback.print_exc()
        if "403" in str(e):
            print(
                "Resource not accessible by integration. Please check the app's permissions and installation."
            )
        return None, None, None


def has_webhooks(repo):
    """
    Checks if a repository has any webhooks configured.

    :param repo: The repository object (from PyGithub).
    :return: True if the repository has webhooks, False otherwise.
    """
    try:
        hooks = repo.get_hooks()  # Get all webhooks for the repository
        if hooks.totalCount > 0:
            print(f"Repository '{repo.name}' has {hooks.totalCount} webhook(s).")
            return True
        else:
            print(f"Repository '{repo.name}' has no webhooks.")
            return False
    except Exception as e:
        print(f"Error checking webhooks for repository '{repo.name}': {e}")
        return False


g, account_login, account_type = test_github_app_auth()

if g:
    # Get a specific repository
    org_name = "autodesk-test"  # Replace with your organization name
    repo_name = "BeboTest"  # Replace with your repository name
    try:
        org = g.get_organization(org_name)
        repo = org.get_repo(repo_name)

        # Check if the repository has webhooks
        if has_webhooks(repo):
            print(f"The repository '{repo_name}' has webhooks configured.")
        else:
            print(f"The repository '{repo_name}' does not have any webhooks.")
    except Exception as e:
        print(f"Error accessing repository '{repo_name}': {e}")
else:
    print("Failed to authenticate with GitHub.")
