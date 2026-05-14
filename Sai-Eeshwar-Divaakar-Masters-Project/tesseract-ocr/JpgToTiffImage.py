#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import PrintFormat 
import JsonReadWrite 
from TextColors import bcolors
from pathlib    import Path
import subprocess

import argparse
import glob
import sys
import os

sys.path.insert(0, "../projects" )
sys.path.insert(0, "../common" )

class JpgToTiffImage:
    def __init__( self, filePattern, outputFolder="processing/tiffs", grayscale=False, blur=False, threshold=None,
                 compress=False, dryrun=False, debug=False ):
        self.workingDirectory = os.path.realpath('.')

        # always parse arguments from now on, no complex main functions
        self.debug       = debug
        self.dryrun      = dryrun
        self.compress    = compress
        self.blur        = blur
        self.grayscale   = grayscale
        self.threshold   = threshold
        self.filePattern = filePattern
        self.outputFolder= outputFolder

        if self.outputFolder == None:
            self.outputFolder="processing/tiffs"

        if os.path.exists( os.path.dirname(filePattern) ) == False:
            print( "Error: No inputs folder %s in current working directory. Stop." % os.path.dirname(filePattern) )
            sys.exit(1)

        self.processAllFiles()

    def processAllFiles( self ):
        print( "Starting in working directory", self.workingDirectory ) 
        print( "Processing all Files..." )
        print( "Searching through...", self.workingDirectory + '/' + self.filePattern + "*" )
        inputFolderNames = glob.glob( self.workingDirectory + '/' + self.filePattern + "*" )
        print( "JPG filenames:", inputFolderNames )

        # create output folder if doesn't exist already
        os.makedirs( self.outputFolder, exist_ok=True )

        for inputFolderName in inputFolderNames:
            self.extract300DpiImagesFromJpeg( inputFolderName )

    def extract300DpiImagesFromJpeg( self, inputFolderName ):
        baseFolderName = os.path.basename(inputFolderName)
        fileNames = glob.glob(inputFolderName + '/*.jpg')
        print( "Number of jpg files in folder:", baseFolderName, "=", len( fileNames) )
        if len(fileNames) == 0:
            fileNames = glob.glob(inputFolderName + '/*.JPG')
            print( "Number of JPG files in folder:", baseFolderName, "=", len( fileNames) )
            if len(fileNames) > 0:
               jpgSuffix = ".JPG"
        else:
            jpgSuffix=".jpg"
        outputImageFolderName = os.path.join(self.outputFolder,baseFolderName)

        if os.path.exists( outputImageFolderName ) == False:
            print( "creating directory:", outputImageFolderName )
            os.makedirs( outputImageFolderName, exist_ok=True )

        print( bcolors.OKCYAN, "\bGenerating the image pages in: ", outputImageFolderName, bcolors.ENDC  )


        for filename in fileNames:
            tiffFileName   = os.path.basename(filename).replace(jpgSuffix,'.tif')
            outputFileName = os.path.join(outputImageFolderName,tiffFileName)
            if os.path.exists( outputFileName ):
                print( "Already generated:", outputFileName )
            else:
                runCommand = ['convert', filename, outputFileName ]
                if self.threshold != None:
                    runCommand[1:1] = ['-threshold', self.threshold ]
                if self.blur == True:
                    runCommand[1:1] = ['-adaptive-blur','0x1.25','-sharpen','0x3+1+0']
                    #runCommand[1:1] = ['-linear-stretch','5%x10%', '-adaptive-blur','0x1.2', '-statistic','median','3x3', '-sharpen','0x1', '-threshold','50%', '-morphology', 'Open', 'Disk:1.0']
                    #runCommand[1:1] = ['-linear-stretch','5%x10%','-adaptive-blur', '0x1.2','-sharpen','0x1','-threshold','50%','-morphology', 'Open', 'Disk:1.0']
                if self.compress == True:
                    runCommand[1:1] = ['-compress', 'lzw']
                if self.grayscale == True:
                    runCommand[1:1] = ['-colorspace', 'gray']

                print( bcolors.OKBLUE, runCommand, bcolors.ENDC )
                if self.dryrun == False:
                    subprocess.run( runCommand )

        print( bcolors.OKGREEN, "\bFinished in working directory: ", "processing/tiffs/" + baseFolderName, bcolors.ENDC  )

        #os.chdir( self.workingDirectory )
        
def parse_args():
    parser = argparse.ArgumentParser()

    parser.add_argument( "-d",  "--debug",         dest='debug',       action='store_true', help="Debug mode adds verbose output" )
    parser.add_argument( "-dr", "--dryrun",        dest='dryrun',      action='store_true', help="Dryrun mode simulates execution of the code" )
    parser.add_argument( "-t",  "--tiff",          dest="createTiffs", action='store_true', help="Save all files in tiff format (default)" )
    parser.add_argument( "-c",  "--compress",      dest="compress",    action='store_true', help="Compress the tiffs (LZW lossless)" )
    parser.add_argument( "-b",  "--gaussian-blur", dest="blur",        action='store_true', help="Perform gaussian blur 0x1.0" )
    parser.add_argument( "-g",  "--grayscale",     dest="grayscale",   action='store_true', help="Change image to grayscale image" )
    parser.add_argument( "-th",  "--threshold",    dest="threshold",   help="Change threshold to X%, include % sign" )
    parser.add_argument( "-o",  "--output",        dest="outputFolder", help="outputFolder can be defined, but defaults to processing/tiffs" )
    parser.add_argument( "filePattern",            help="JPG file pattern found in ./inputs/FolderA/PartFolderB for example" )
    return parser.parse_args()

if __name__ == "__main__":
    parser = parse_args()

    JpgToTiffImage(parser.filePattern, parser.outputFolder, 
                   parser.grayscale, parser.blur, parser.threshold,
                   parser.compress, parser.dryrun, parser.debug)
