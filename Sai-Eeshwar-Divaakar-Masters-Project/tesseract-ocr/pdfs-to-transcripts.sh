#!/usr/bin/env bash
#
# traverses the given folder recursively (default is a deep traversal). Creates json/dir-paths.json
#
# set up variables
currdir=`pwd`
volume="$1"
mkdir -p ./outputs

# variables that make the process work. These two variables
# Google Drive input and output
googleSource="VRTI RAW DATASETS:IMC_1998_DrennanMcTier/"
googleTarget="VRTI CURATED DATASETS:IMC Approved/IMC_1998_DrennanMcTier/"

# layout of the collection, reuse in other collections
repo="IMC"
collection="1998_DrennanMcTier"
collectionLong="1998_DrennanMcTier"

# source folder setup and target folder setup (what we have and want)
sourceFolder="${collection}-${volume}"
targetFolder="${repo}_${collectionLong}_${volume}"
targetRoot="${repo}_${collectionLong}"

# python output files from running main with renaming
changeFile="csv-images/renamed-paths-${sourceFolder}.csv"

# Download all PDFs
#echo rclone copy "${googleSource}${sourceFolder}" ./inputs/${sourceFolder}
#rclone copy "${googleSource}${sourceFolder}" ./inputs/${sourceFolder}


# Extract all images from PDFs that contain the matching string "IMC"
patternMatch="IMC"
time python ./PdfToImageExtraction.py --tiff $patternMatch

python ./TesseractOcr.py ./processing/tiffs

# build the doc.xml, transcript folder and images folder for each set of tiffs
for i in `ls -1 outputs`
do
        python ./ImageToImage.py ./processing/tiffs ./outputs/$i/images tif jpg
	python ./ConstructDocumentXml.py outputs/$i
done

pageCounter=0
for i in `ls -1 inputs/downloaded-pdfs/`
do
    count=`pdfinfo inputs/downloaded-pdfs/$i | grep Pages | sed -E "s/Pages: //"`
    pageCounter=$((pageCounter+count))
done

echo "Total PDF Count $pageCounter"

tiffCount=`find processing/tiffs -name '*.tif' | wc -l`
echo "Total TIF Count $tiffCount"
jpegCount=`find outputs -name '*.jpg' | wc -l`
echo "Total JPG Count $jpegCount"
pageCount=`find outputs -name "${repo}*.xml" | wc -l`
echo "Total XML Count $pageCount"

#echo rclone copy ./outputs/ "${googleTarget}"
#rclone copy ./outputs/ "${googleTarget}" 
