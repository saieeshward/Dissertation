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

class PdfToImageExtraction:
    def __init__( self, filePattern, isJpegFormat=False, compress=False, dryrun=False, debug=False ):
        self.workingDirectory = os.path.realpath('.')

        # always parse arguments from now on, no complex main functions
        self.debug       = debug
        self.dryrun      = dryrun
        self.compress    = compress
        self.isJpegFormat= isJpegFormat
        self.filePattern = filePattern

        if os.path.exists( 'inputs/downloaded-pdfs' ) == False:
            print( "Error: No inputs/downloaded-pdfs folder in current working directory. Stop." )
            sys.exit(1)

        self.processAllFiles()

    def processAllFiles( self ):
        print( "Starting in working directory", self.workingDirectory ) 
        print( "Processing all Files..." )
        inputFileNames = glob.glob( self.workingDirectory + '/inputs/downloaded-pdfs/*' + self.filePattern + '*pdf' )
        print( "Pdf filenames:", inputFileNames )

        self.rootImageFolderName = os.path.join(self.workingDirectory,'processing')
        print( "creating directory:", self.rootImageFolderName )
        os.makedirs( self.rootImageFolderName, exist_ok=True )

        self.rootImageFolderName = os.path.join(self.workingDirectory,'processing/tiffs')
        print( "creating directory:", self.rootImageFolderName )
        os.makedirs( self.rootImageFolderName, exist_ok=True )

        for inputFileName in inputFileNames:
            self.extract300DpiImagesFromPdf( inputFileName )

    def extract300DpiImagesFromPdf( self, filename ):
        baseFileName = os.path.basename(filename)
        dirname = baseFileName[:-4]
        outputImageFolderName = os.path.join(self.rootImageFolderName,dirname)

        if os.path.exists( outputImageFolderName ) == False:
            print( "creating directory:", outputImageFolderName )
            os.makedirs( outputImageFolderName, exist_ok=True )

        print( bcolors.OKCYAN, "\bGenerating the image pages in: ", "processing/tiffs/" + dirname, bcolors.ENDC  )

        outputCompleteMark = os.path.join( outputImageFolderName, "COMPLETED.mark"  )

        if not (os.path.exists( outputCompleteMark ) ):
            if self.isJpegFormat == False:
                if self.compress == False:
                    runCommand = ['pdftocairo', '-tiff', '-r', '300', filename, os.path.join(outputImageFolderName,dirname) ]
                else:
                    runCommand = ['pdftocairo', '-tiff', '-r', '300', '-gray', '-tiffcompression', 'lzw', filename, os.path.join(outputImageFolderName,dirname) ]
            else:
                runCommand = ['pdftocairo', '-jpeg', filename, os.path.join(outputImageFolderName,dirname) ]
            print( runCommand )
            subprocess.run( runCommand )

            runCommand = ['touch', outputCompleteMark ] 
            subprocess.run( runCommand )
        else:
            print( "Tiffs previous created for: ", Path(outputImageFolderName).relative_to(Path(self.workingDirectory)) )

        print( bcolors.OKGREEN, "\bFinished in working directory: ", "processing/tiffs/" + dirname, bcolors.ENDC  )

        #os.chdir( self.workingDirectory )
        
def parse_args():
    parser = argparse.ArgumentParser()

    parser.add_argument( "-d",  "--debug",   dest='debug', action='store_true', help="Debug mode adds verbose output" )
    parser.add_argument( "-dr", "--dryrun",  dest='dryrun', action='store_true', help="Dryrun mode simulates execution of the code" )
    parser.add_argument( "-t",  "--tiff",   dest="createTiffs", action='store_true', help="Save all files in tiff format (default)" )
    parser.add_argument( "-j",  "--jpeg",   dest="createJpegs", action='store_true', help="Save all files in jpeg format" )
    parser.add_argument( "-c",  "--compress",   dest="compress", action='store_true', help="Compress the tiffs and grayscale them (lossless)" )
    parser.add_argument( "filePattern",  help="PDF file pattern found in ./inputs/downloaded-pdfs" )
    return parser.parse_args()

if __name__ == "__main__":
    parser = parse_args()

    PdfToImageExtraction(parser.filePattern, parser.createJpegs, parser.compress, parser.dryrun, parser.debug)
