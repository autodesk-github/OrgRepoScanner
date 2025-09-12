from github import GithubIntegration
from dotenv import load_dotenv
import os

def list_installations():
    load_dotenv()
    
    app_id = os.getenv('GITHUB_APP_ID')
    with open('private-key.pem', 'r') as f:
        private_key = f.read()
    
    # Create integration with api.github.com explicitly
    integration = GithubIntegration(
        app_id,
        private_key,
        base_url="https://api.github.com"
    )
    
    print(f"Checking installations for App ID: {app_id}")
    try:
        installations = integration.get_installations()
        print("\nFound installations:")
        for install in installations:
            print(f"- ID: {install.id}")
            print(f"  Account: {install.account.login}")
            print(f"  Type: {install.account.type}")
            print()
    except Exception as e:
        print(f"Error listing installations: {e}")

if __name__ == "__main__":
    list_installations()

