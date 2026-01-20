# Layout

Each set of data contains multiple images each with a matching json and xml transcription produced by Transkribus.

There are 3 use cases. The first one contains one column handwritten data, whilst the others contain printed pages.

# Possible lines of inquiry for inference 

Each json file contains spurious(deciteful) data such as dates and page numbers that don't align to columns.

It would be good if these can be ignored (based on a closeness nearest-neighbours algorithm).

It is probably a good idea to view the bounding boxes without their associated text (using matplotlib or another visual tool) to see whether patterns emerge. 
Differing heights of bounding boxes could lead to the ability to infer titles and subtitles.

