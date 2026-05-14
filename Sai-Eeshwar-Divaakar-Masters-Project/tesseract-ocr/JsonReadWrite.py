#!/usr/bin/env python
import json
import sys
import os

def read(filename: str):
    if not os.path.exists( filename ):
        print( "Error: the filename does not exist at:", filename )
        sys.exit(1)

    with open(filename) as f_in:
        data = json.load(f_in)
    return data

def write(filename: str, data):
    with open(filename,"w") as f_out:
        json.dump( data, f_out, sort_keys=True, ensure_ascii=False, indent=4 )
