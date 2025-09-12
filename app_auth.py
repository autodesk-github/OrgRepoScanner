import os
import time
import requests
import traceback
from github import Auth, Github, GithubIntegration, BadCredentialsException
from dotenv import load_dotenv

load_dotenv()


def get_installation_access_token(app_id, private_key, installation_id, base_url=None):
    """
    Retrieves the installation access token for a GitHub App.
    """
    try:
        if base_url and base_url != "https://github.com":
            integration = GithubIntegration(
                app_id, private_key, base_url=f"{base_url}/api/v3"
            )
        else:
            integration = GithubIntegration(app_id, private_key)

        access_token = integration.get_access_token(installation_id).token
        return access_token
    except Exception as e:
        print(f"Failed to get installation access token: {e}")
        raise


def get_github_client(app_id, private_key, installation_id, base_url=None):
    """
    Creates an authenticated GitHub client using the installation access token.
    """
    try:
        access_token = get_installation_access_token(
            app_id, private_key, installation_id, base_url
        )

        if base_url and base_url != "https://github.com":
            api_url = f"{base_url}/api/v3"
            return Github(base_url=api_url, login_or_token=access_token)
        else:
            return Github(login_or_token=access_token)
    except Exception as e:
        print(f"Failed to create GitHub client: {e}")
        raise


def get_org_name_from_installation(app_id, private_key, installation_id, base_url=None):
    """
    Retrieves the organization name where the GitHub App is installed.

    :param app_id: The GitHub App ID.
    :param private_key: The private key of the GitHub App.
    :param installation_id: The installation ID of the GitHub App.
    :param base_url: The base URL for GitHub Enterprise (optional).
    :return: The name of the organization or user where the app is installed.
    """
    try:
        # Create a GithubIntegration object
        if base_url and base_url != "https://github.com":
            integration = GithubIntegration(
                app_id, private_key, base_url=f"{base_url}/api/v3"
            )
        else:
            integration = GithubIntegration(app_id, private_key)

        # Get the installation object
        installations = integration.get_installations()
        for installation in installations:
            if installation.id == int(installation_id):
                account = installation.account
                return account.login  # Return the organization or user name

        print(f"No installation found with ID {installation_id}.")
        return None
    except Exception as e:
        print(f"Error fetching organization name: {e}")
        return None


def authenticate_github_instance(base_url, app_id, private_key_path, installation_id):
    """
    Authenticates a single GitHub instance using the provided parameters.

    :param base_url: The base URL for the GitHub instance.
    :param app_id: The GitHub App ID.
    :param private_key_path: The file path to the private key of the GitHub App.
    :param installation_id: The installation ID of the GitHub App.
    :return: An authenticated GitHub client.
    """
    try:
        # Load the private key from the file
        with open(private_key_path.strip(), "r") as key_file:
            private_key = key_file.read()

        # Authenticate the GitHub client
        client = get_github_client(
            app_id.strip(), private_key, installation_id.strip(), base_url.strip()
        )
        print(f"Authenticated successfully for {base_url.strip()}")
        return client
    except Exception as e:
        print(f"Failed to authenticate for {base_url.strip()}: {e}")
        return None
