"""Danger 10. Same command line as Danger 9, with Studio 10 enabled."""
import os,runpy
if __name__=="__main__":
    os.environ["DANGER_STUDIO10"]="1"
    runpy.run_module("danger9",run_name="__main__")
