import csv
import os
from dotenv import load_dotenv

load_dotenv()

output_script_path = os.path.join(
    os.getcwd(), "migrate.ps1"
)  # Path for output ps script, could be set to gei working directory


def generate_migration_script(csv_file_path, source_org, target_org, source_git):
    """
    Generates a PowerShell migration script from a CSV file.

    :param csv_file_path: Path to the input CSV file (e.g., repoList.csv).
    :param output_script_path: Path to the output PowerShell script (e.g., migrate.ps1).
    :param source_org: The source organization name.
    :param target_org: The target organization name.
    :param ghes_api_url: The GitHub Enterprise Server API URL.
    :param source_git: The source Git URL.
    """
    try:
        # Static parts of the PowerShell script
        script_header = f"""#!/usr/bin/env pwsh

# =========== Generated Migration Script ===========

function ExecAndGetMigrationID {{
    param (
        [scriptblock]$ScriptBlock
    )
    $MigrationID = & @ScriptBlock | ForEach-Object {{
        Write-Host $_
        $_
    }} | Select-String -Pattern "\\(ID: (.+)\\)" | ForEach-Object {{ $_.matches.groups[1] }}
    return $MigrationID
}}

if (-not $env:GH_PAT) {{
    Write-Error "GH_PAT environment variable must be set to a valid GitHub Personal Access Token with the appropriate scopes."
    exit 1
}} else {{
    Write-Host "GH_PAT environment variable is set and will be used to authenticate to GitHub."
}}

$Succeeded = 0
$Failed = 0
$RepoMigrations = [ordered]@{{}}

# =========== Organization: {source_org} ===========
"""
        script_footer = """
# =========== Waiting for all migrations to finish ===========

foreach ($Repo in $RepoMigrations.Keys) {
    if ($RepoMigrations[$Repo]) {
        gh gei wait-for-migration --migration-id $RepoMigrations[$Repo]
        if ($lastexitcode -eq 0) {
            $Succeeded++
        } else {
            $Failed++
        }
    }
}

Write-Host =============== Summary ===============
Write-Host Total number of successful migrations: $Succeeded
Write-Host Total number of failed migrations: $Failed

if ($Failed -ne 0) {
    exit 1
}
"""

        # Open the output PowerShell script for writing
        with open(output_script_path, mode="w") as ps_script:
            # Write the static header
            ps_script.write(script_header)

            # Open the CSV file and process each repository
            with open(csv_file_path, mode="r") as csv_file:
                csv_reader = csv.DictReader(csv_file)

                ps_script.write("# === Queuing repo migrations ===\n")
                for row in csv_reader:
                    # Skip repos where skip is True
                    if row.get("skip", "").lower() == "true":
                        continue
                    repo_name = row["name"]
                    archived = row["archived"].lower() == "true"
                    visibility = "private" if archived else "internal"

                    # Write the migration command for each repository
                    ps_script.write(
                        f'$MigrationID = ExecAndGetMigrationID {{ gh gei migrate-repo --github-source-org "{source_org}" --source-repo "{repo_name}" --github-target-org "{target_org}" --target-repo "{source_org}_{repo_name}" --ghes-api-url "{source_git}/api/v3" --queue-only --target-repo-visibility {visibility} }}\n'
                    )
                    ps_script.write(
                        f'$RepoMigrations["{repo_name}"] = $MigrationID\n\n'
                    )

            # Write the static footer
            ps_script.write(script_footer)

        print(f"Migration script generated successfully at: {output_script_path}")

    except Exception as e:
        print(f"Error generating migration script: {e}")


def run_github_enterprise_importer(migrate_script_path):
    """
    Runs the GitHub Enterprise Importer PowerShell script.
    Prompts for GH_PAT and GH_SOURCE_PAT if not set, and provides a link to generate one.
    Prints output in real time to the terminal.
    """
    import subprocess
    import os

    source_git_url = os.getenv(
        "source_Git", "https://github.com"
    )  # fallback if not set
    destination_git_url = os.getenv("destination_Git", "https://github.com")
    # Check GH_PAT
    if "GH_PAT" not in os.environ or not os.environ["GH_PAT"]:
        print(
            "GH_PAT environment variable is not set.\n"
            "You need a GitHub Personal Access Token with the appropriate scopes.\n"
            f"Generate one here: {source_git_url}/settings/tokens"
        )
        gh_pat = input("Please enter your GitHub Personal Access Token (GH_PAT): ")
        os.environ["GH_PAT"] = gh_pat

    # Check GH_SOURCE_PAT
    if "GH_SOURCE_PAT" not in os.environ or not os.environ["GH_SOURCE_PAT"]:
        print(
            "GH_SOURCE_PAT environment variable is not set.\n"
            "You need a GitHub Personal Access Token for the source environment.\n"
            f"Generate one here: {destination_git_url}/settings/tokens"
        )
        gh_source_pat = input(
            "Please enter your GitHub Source Personal Access Token (GH_SOURCE_PAT): "
        )
        os.environ["GH_SOURCE_PAT"] = gh_source_pat

    print(f"Running migration script: {migrate_script_path}\n")
    try:
        process = subprocess.Popen(
            ["pwsh", migrate_script_path],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            env=os.environ,
        )
        for line in process.stdout:
            print(line, end="")
        process.wait()
        if process.returncode != 0:
            print(f"\nMigration script exited with code {process.returncode}")
    except Exception as e:
        print(f"Error running migration script: {e}")
