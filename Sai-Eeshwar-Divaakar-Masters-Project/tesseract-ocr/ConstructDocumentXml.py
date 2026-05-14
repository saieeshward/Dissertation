#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import re
import sys
import glob
import time
import argparse

from natsort import natsorted
from PIL     import Image

class ConstructTranskribusDocumentXml:
    def __init__( self, documentXmlRootFolder, dryrun=False, debug=False ):
        print( "Top level folder:", documentXmlRootFolder )
        self.debug             = debug
        self.dryrun            = dryrun
        self.workingDirectory  = os.path.realpath( os.getcwd() )

        # define paths
        self.rootFolder        = os.path.realpath( documentXmlRootFolder ) 
        print( "Output will be written to:", self.rootFolder )
        self.outputTarget      = os.path.join( self.rootFolder, "doc.xml" )
        if os.path.exists( self.outputTarget ):
            print( "doc.xml already generated for:", os.path.basename( self.rootFolder ) )
            return

        # write doc.xml using header, multiple pages and footer
        self.fp = open( os.path.join( self.rootFolder, "doc.xml" ), "w" )
        self.readDocumentHeader()
        self.populateXmlVariablesUsingFolderInfo()
        self.readDocumentFootersAndWrite()
        self.fp.close()

    def readDocumentHeader( self ):
        self.imageVariables = {}
        self.header = self.readTextFile( "../common-data/doc-header.xml" )
        self.imageVariables['IMAGE_FOLDER_NAME'] = os.path.basename(self.rootFolder)
        self.imageVariables['IMAGE_FOLDER_FULL_PATH'] = self.rootFolder
        self.variablesToReplace( self.header )

    def readDocumentFootersAndWrite( self ):
        self.footer = self.readTextFile( "../common-data/doc-footer.xml" )
        self.variablesToReplace( self.footer )
        self.readReplaceAndWrite( self.footer )

    def variablesToReplace( self, linesOfXml ):
        for line in linesOfXml:
           capitalisedList = re.findall('(IMAGE_[A-Z_]+)',line) 
           if len(capitalisedList) > 0:
               if capitalisedList[0] not in self.imageVariables:
                   self.imageVariables[capitalisedList[0]] = ""

    def readReplaceAndWrite( self, contentList ):
        self.pageBody = self.readTextFile( "../common-data/doc-body.xml" )
        for line in contentList:
           capitalisedList = re.findall('(IMAGE_[A-Z_]+)',line) 
           if len(capitalisedList) > 0:
               key = capitalisedList[0]
               if key in self.imageVariables:
                   if self.imageVariables[key] != "":
                       outputLine = line.replace( key, self.imageVariables[key] ) 
                       if self.dryrun == False:
                           self.fp.write( outputLine + "\n" ) 
                       if self.debug == True:
                           print( outputLine )
                   else:
                       print( "Error: doc.xml value not set for variable:", key )
                       sys.exit(1)
               else:
                   print( "Error: original 3 template files not read correctly, stray:", key )
                   sys.exit(1)
           else:
               if line != "":
                   if self.dryrun == False:
                       self.fp.write( line + "\n" ) 
                   if self.debug == True:
                       print( line )

    def populateXmlVariablesUsingFolderInfo( self ):
        outputImagesEndpoint      = self.rootFolder + "/images"
        outputTranscriptsEndpoint = self.rootFolder + "/transcript"
        if ( not os.path.exists(self.rootFolder) ): 
            print( "Image folder does not exist yet for:", self.rootFolder )
            sys.exit(1)
        else:
            if ( not os.path.exists(outputImagesEndpoint ) ):
                print( "./images do not exist yet for:", self.rootFolder )
                sys.exit(1)
            if ( not os.path.exists(outputTranscriptsEndpoint ) ):
                print( "./transcripts do not exist yet for:", self.rootFolder )
                sys.exit(1)

            imageFilePaths = natsorted(glob.glob( outputImagesEndpoint + "/*" ))
            self.imageVariables['IMAGE_PAGE_COUNT']       = str(len( imageFilePaths ))
            self.readReplaceAndWrite( self.header )
            pageNumber = 1
            print( "Writing page:" )
            for imageFilePath in imageFilePaths:
                imageFileName             = os.path.basename( imageFilePath )
                xmlFileName               = imageFileName.replace('.jpg','.xml')
                xmlFilePath               = os.path.join( outputTranscriptsEndpoint, xmlFileName )
                width, height             = Image.open(imageFilePath).size
                self.imageVariables['IMAGE_NAME']                 = imageFileName
                self.imageVariables['IMAGE_FULL_PATH']            = imageFilePath
                self.imageVariables['IMAGE_XML_FULL_PATH']        = xmlFilePath
                self.imageVariables['IMAGE_PAGE_NUMBER']          = str(pageNumber)
                print( str(pageNumber) + " ", end='' )
                self.imageVariables['IMAGE_TIMESTAMP']            = str(int(time.time()))
                self.imageVariables['IMAGE_WIDTH']                = str(width)
                self.imageVariables['IMAGE_HEIGHT']               = str(height)
                self.readReplaceAndWrite( self.pageBody )
                pageNumber += 1
            print( "\nTotal Pages written to doc.xml", pageNumber-1 )

    def readTextFile( self, fileName ):
        fullFilePath = os.path.join( self.workingDirectory, fileName )
        if ( not os.path.exists( fullFilePath ) ):
            print( "Error: Working directory must be wrong:", self.workingDirectory )
            sys.exit(1)
        return open(fullFilePath,'r').read().split('\n')

def parse_args():
    parser = argparse.ArgumentParser()

    parser.add_argument( "-d",  "--debug",   dest='debug', action='store_true', help="Debug mode adds verbose output" )
    parser.add_argument( "-dr", "--dryrun",  dest='dryrun', action='store_true', help="Dryrun mode simulates execution of the code" )
    parser.add_argument( "documentXmlRootFolder",  help="folder that will contain the document.xml" )
    return parser.parse_args()

if __name__ == "__main__":
    parser = parse_args()
    ConstructTranskribusDocumentXml(parser.documentXmlRootFolder, parser.dryrun, parser.debug)
