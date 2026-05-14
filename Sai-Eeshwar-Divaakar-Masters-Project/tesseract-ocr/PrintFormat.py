#!/usr/bin/env python

import os

def headAndShape( df ):
    print( "Matrix of values (shape): %d x %d" % ( df.shape[0], df.shape[1] ) )
    print( df.head() )

def printDividerToScreen( text="" ):
    textLength = len(text)
    numberOfLeadingHyphens = int(50-len(text)/2)-1
    if textLength % 2 == 0:
       numberOfTrailingHyphens = numberOfLeadingHyphens
    else:
       numberOfTrailingHyphens = numberOfLeadingHyphens-1
    print( '-' * numberOfLeadingHyphens + text.upper() + '-' * numberOfTrailingHyphens )

def writeLogFile( aList, outputFileName ):
    os.makedirs( 'logs', exist_ok=True )
    fp = open( "logs/" + outputFileName, "w" ) 
    for line in aList:
        fp.write(line + '\n')
    fp.close()
    printDividerToScreen( "Output Log to: logs/" + outputFileName )
