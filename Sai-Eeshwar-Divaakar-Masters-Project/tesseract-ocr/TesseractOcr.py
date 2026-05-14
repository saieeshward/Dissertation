#!/usr/bin/env python

import os
import sys
import glob
from TextColors import bcolors
from PIL import Image

import xml.etree.ElementTree as ET

from pathlib import Path
from datetime import datetime

import subprocess
import argparse


class TesseractOcr:
    def __init__(self, folderName, isAltoOnly=False, sparse=False, columns=False, dryrun=False, debug=False):
        self.workingDir = os.path.realpath('.')
        self.rootFolder = os.path.realpath( folderName )
        if os.path.exists( self.rootFolder ) :
            self.isAltoOnly = isAltoOnly
            self.dryrun     = dryrun
            self.debug      = debug
            self.sparse     = sparse
            self.columns    = columns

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
        inputFileList = glob.glob( folderName + "/*.tif" )
        if len( inputFileList ) == 0:
            inputFileList = glob.glob( folderName + "/*.jpg" )

        outputFolder = os.path.basename( folderName )
        outputImagesFolder = os.path.join( 'outputs', outputFolder, 'images')
        os.makedirs( outputImagesFolder, exist_ok=True )
        print( "Creating JPEG folder:",bcolors.OKBLUE, outputImagesFolder, bcolors.ENDC )
        os.makedirs( outputImagesFolder, exist_ok=True )

        outputTranscriptFolder = os.path.join( 'outputs', outputFolder, 'transcript' )

        os.makedirs( outputImagesFolder, exist_ok=True )
        print( "Populate folder:",bcolors.OKBLUE, outputTranscriptFolder, bcolors.ENDC )
        os.makedirs( outputTranscriptFolder, exist_ok=True )

        for fullFilePath in inputFileList:
            print( "Generating ALTO file for:", fullFilePath ) 
            baseFileDir  = os.path.dirname(fullFilePath)
            baseFileName = os.path.basename(fullFilePath)
            baseFileXml  = baseFileName[:-4] + ".xml"
            transcriptionFileXml = os.path.join( outputTranscriptFolder, baseFileXml ) 

            if self.isAltoOnly == False:
                if not( os.path.exists( transcriptionFileXml ) ):
                    # use an input file, create a temporary output file, ALTO is intermediate format
                    tessFromTo = ['tesseract', fullFilePath, 'tempFile']
                    # generate a temporarily alto XML file and then convert it to a page XML file
                    modelUsed  = ['--tessdata-dir','/usr/share/tesseract-ocr/best', '-l', 'eng', '--oem', '1', 'alto' ]
                    # oem=1 means use Neural nets LSTM, language set to English, ALTO XML output

                    tesseractList = tessFromTo.copy()
                    tesseractList.extend(modelUsed)

                    if self.sparse:
                        pageSpaceModel = ['--psm', '11']
                    elif self.columns:
                        pageSpaceModel = ['--psm', '6'] 
                    else:
                        pageSpaceModel = ['--psm', '3']
                        with Image.open(fullFilePath) as img:
                             # At this point, 0% of the pixels are in memory
                             w, h = img.size 
                             if ( h > 1.5 * w ):
                                 print( bcolors.FAIL, "Default model won't work, very
                                  long page, change to sparse model (psm=11)", bcolors.ENDC )
                                 pageSpaceModel = ['--psm', '11']

                    tesseractList[3:3] = pageSpaceModel
                   
                    print( bcolors.OKGREEN, ' '.join(tesseractList), bcolors.ENDC )
                    subprocess.run( tesseractList )

                    self.altoXmlToPageXml( 'tempFile.xml', transcriptionFileXml )
                    print( "Created Transcript:", transcriptionFileXml )
                    os.system('rm tempFile.xml')
                else:
                    print( "Page XML Transcript already exists:", transcriptionFileXml )
            else:
                # create only 
                if not( os.path.exists( transcriptionFileXml ) ):
                    tesseractList = ['tesseract', fullFilePath, transcriptionFileXml, '-l', 'eng', '--oem','1', 'alto' ]
                    print( bcolors.OKGREEN, ' '.join(tesseractList), bcolors.ENDC )
                    subprocess.run( tesseractList )
                else:
                    print( "ALTO Transcript already exists:", transcriptionFileXml )
        
    def altoXmlToPageXml(self, alto_file, page_file):
        # Tesseract ALTO namespace
        ALTO_NS = 'http://www.loc.gov/standards/alto/ns-v3#'
        PAGE_NS = 'http://schema.primaresearch.org/PAGE/gts/pagecontent/2013-07-15'
    
        ns = {'a': ALTO_NS}
        ET.register_namespace('', PAGE_NS)

        try:
            tree = ET.parse(alto_file)
            root = tree.getroot()
        except Exception as e:
            print(f"Parse Error: {e}")
            return

        # Create Page XML Root
        page_root = ET.Element(f"{{{PAGE_NS}}}PcGts")
        metadata = ET.SubElement(page_root, f"{{{PAGE_NS}}}Metadata")
        ET.SubElement(metadata, f"{{{PAGE_NS}}}Created").text = datetime.now().isoformat()
    
        # Find the Page tag in ALTO
        alto_page = root.find('.//a:Page', ns)
        if alto_page is None:
            print("Could not find <Page> element in ALTO. Check namespace.")
            return
    
        page_elem = ET.SubElement(page_root, f"{{{PAGE_NS}}}Page")
        page_elem.set('imageFilename', alto_file.replace('.xml', '.tif'))
        page_elem.set('imageWidth', alto_page.get('WIDTH'))
        page_elem.set('imageHeight', alto_page.get('HEIGHT'))
    
        # Iterate through TextBlocks
        for block in root.findall('.//a:TextBlock', ns):
            region = ET.SubElement(page_elem, f"{{{PAGE_NS}}}TextRegion")
            region.set('id', block.get('ID'))
            
            # Bounding box points
            bx, by = block.get('HPOS'), block.get('VPOS')
            bw, bh = block.get('WIDTH'), block.get('HEIGHT')
            points = f"{bx},{by} {int(bx)+int(bw)},{by} {int(bx)+int(bw)},{int(by)+int(bh)} {bx},{int(by)+int(bh)}"
            ET.SubElement(region, f"{{{PAGE_NS}}}Coords").set('points', points)
    
            # Iterate through Lines
            for line in block.findall('.//a:TextLine', ns):
                line_elem = ET.SubElement(region, f"{{{PAGE_NS}}}TextLine")
                line_elem.set('id', line.get('ID'))
                
                # Line points
                lx, ly = line.get('HPOS'), line.get('VPOS')
                lw, lh = line.get('WIDTH'), line.get('HEIGHT')
                l_pts = f"{lx},{ly} {int(lx)+int(lw)},{ly} {int(lx)+int(lw)},{int(ly)+int(lh)} {lx},{int(ly)+int(lh)}"
                ET.SubElement(line_elem, f"{{{PAGE_NS}}}Coords").set('points', l_pts)
    
                # Extract Text Strings
                text_content = " ".join([s.get('CONTENT', '') for s in line.findall('.//a:String', ns)])
                text_equiv = ET.SubElement(line_elem, f"{{{PAGE_NS}}}TextEquiv")
                ET.SubElement(text_equiv, f"{{{PAGE_NS}}}Unicode").text = text_content
    
        # Write output
        out_tree = ET.ElementTree(page_root)
        out_tree.write(page_file, encoding='utf-8', xml_declaration=True)
        print(f"Successfully converted {alto_file} to {page_file}")

def parse_args():
    parser = argparse.ArgumentParser()

    parser.add_argument( "-d",  "--debug",   dest='debug', action='store_true', help="Debug mode adds verbose output" )
    parser.add_argument( "-dr", "--dryrun",  dest='dryrun', action='store_true', help="Dryrun mode simulates execution of the code" )
    parser.add_argument( "-a",  "--alto",   dest="onlyAlto", action='store_true', help="defaults usually to page xml, alto bypasses this" )
    parser.add_argument( "-s",  "--sparse",   dest="sparseText", action='store_true', help="set option if text is sparse" )
    parser.add_argument( "-c",  "--columns",   dest="columns", action='store_true', help="assume columns of various width" )
    parser.add_argument( "folderName",  help="folder consisting of nested images to process" )

    return parser.parse_args()

if __name__ == "__main__":
    parser = parse_args()

    TesseractOcr( parser.folderName, parser.onlyAlto, parser.sparseText, parser.columns, parser.dryrun, parser.debug)
