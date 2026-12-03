# AI startup Studio.
This repository is to track the project for the Intro to Artificial intelligence semester. 

## Project description

## Tools
Tools used in this project: 
- pandas
- pandera
- pydantic
- networkx 
- pyvis
- numpy
- Jupyter (ipykernel)


## Installation:
#### Git Clone
Clone this repository using the ssh protocol:
```bash
git clone git@github.com:RohitBharatia/AI_Startup_studio.git
cd /AI_startup_studio
```

#### UV
Ensure you have a working installation of UV.

MacOs/Linux
```bash
curl -sSf https://install.astral.sh/uv | sh
```

Windows:
```bash
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```
Additional documentation can be found at : https://docs.astral.sh/uv/getting-started/installation/

#### .venv building
In your terminal run:
```bash
uv sync
```
This should result in a directory: .venv to be build as well as files like uv.lock.

#### Adding packages:
To add packages to the environment use: 
```bash
uv add <package>
```
Or to add to development environment use:
```bash
uv add --dev <package>
```
To update the packages in the .toml use:
```bash
uv lock --upgrade
```
## File management
Data is not tracked and housed in data/
Files are housed in src/ 

# Collaboration:
## Pushing changes.
To push changes, first ALWAYS RUN:
```bash
git pull --rebase
```

## Remember to always use a branch to add your work
This can be done by creating a branch on your local machine by running:
```bash
git checkout -b <branch_name>
```
or 
```bash
git switch -c <branch_name>
```

Then connect to remote :
```bash
git push -u origin <your_branch_name>
```
Or, once you have work to push, and you haven't connected to remote:
```bash
git push --set-upstream origin <your_branch_name>
```
