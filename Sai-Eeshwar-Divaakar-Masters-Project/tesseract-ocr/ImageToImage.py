#!/usr/bin/env python

import os
import sys
import glob
from TextColors import bcolors

import xml.etree.ElementTree as ET

from pathlib import Path
from datetime import datetime

import subprocess
import argparse


class ConvertFromOneImageFormatToAnother:
    def __init__(self, folderName, outputPattern, inputFormat, outputFormat, dryrun=False, debug=False):
        self.workingDir = os.path.realpath('.')
        self.rootFolder = os.path.realpath( folderName )
        if os.path.exists( self.rootFolder ) :
            self.dryrun     = dryrun
            self.debug      = debug
            self.outputPattern = outputPattern
            self.inputFormat   = inputFormat
            self.outputFormat   = outputFormat

            self.findFolderOrNestedFolders()
            for subFolder in self.subFolders:
                self.processEachFolderInTurn( subFolder )
        else:
            print( "Folder does not exist:", self.rootFolder )

    def findFolderOrNestedFolders(self):
        root_path       = Path(self.rootFolder)
        self.subFolders = [str(Path(self.rootFolder,f.name)) for f in root_path.iterdir() if f.is_dir()]
        print( "List of folders to be traversed:" )
        print( bcolors.OKBLUE, self.subFolders, bcolors.ENDC )

    def processEachFolderInTurn(self, folderName):
        # read all images in the folder
        print( "Looking for files:", folderName + "/*." + self.inputFormat )
        inputFileList = glob.glob( folderName + "/*." + self.inputFormat )

        output = os.path.basename( folderName )
        outputImagesFolder = self.outputPattern.replace( '{output}', output )
        os.makedirs( outputImagesFolder, exist_ok=True )

        print( "Creating JPEG folder:",bcolors.OKBLUE, outputImagesFolder, bcolors.ENDC )

        print( "Input file list", inputFileList )
        for fullFilePath in inputFileList:
            baseFileDir  = os.path.dirname(fullFilePath)
            baseFileName = os.path.basename(fullFilePath)
            baseFileOutf  = baseFileName[:-len(self.outputFormat)] + self.outputFormat
            fullOutfFile  = os.path.join( outputImagesFolder, baseFileOutf ) 

            if not( os.path.exists( fullOutfFile ) ):
                if self.inputFormat.lower() == self.outputFormat.lower():
                    print( 'Same format: cp', fullFilePath, fullOutfFile )
                    subprocess.run( ['cp', fullFilePath, fullOutfFile] )
                else:
                    print( "Different format:", ['convert', fullFilePath, fullOutfFile] )
                    subprocess.run( ['convert', fullFilePath, fullOutfFile] )
            else:
                print( "Output file already created from TIFF:", baseFileName, "-->", fullOutfFile )
        
def parse_args():
    parser = argparse.ArgumentParser()

    parser.add_argument( "-d",  "--debug",   dest='debug', action='store_true', help="Debug mode adds verbose output" )
    parser.add_argument( "-dr", "--dryrun",  dest='dryrun', action='store_true', help="Dryrun mode simulates execution of the code" )
    parser.add_argument( "inputFolderName",  help="folder consisting of nested images to process" )
    parser.add_argument( "outputFolderName", help="folder consisting of nested images to be created" )
    parser.add_argument( "inputFormat",      help="image format (case sensitive)" )
    parser.add_argument( "outputFormat",      help="image format (case sensitive)" )

    return parser.parse_args()

if __name__ == "__main__":
    parser = parse_args()

    ConvertFromOneImageFormatToAnother( parser.inputFolderName, parser.outputFolderName,
                                        parser.inputFormat,     parser.outputFormat, 
                                        parser.dryrun,          parser.debug)
