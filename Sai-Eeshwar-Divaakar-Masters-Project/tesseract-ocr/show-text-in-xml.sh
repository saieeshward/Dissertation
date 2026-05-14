#!/usr/bin/env bash
total=0;
for f in outputs/*/transcript/*.xml;
do count=$(grep -oP '(?<=<Unicode>).*?(?=</Unicode>)' "$f" | wc -w);
        #echo "$f: $count";
        total=$((total + count));
done;
echo "-----------------"; echo "Total Count: $total"
for f in outputs/*/transcript/*$1.xml;
do 
	text=$(grep -oP '(?<=<Unicode>).*?(?=</Unicode>)' "$f");
        echo "$f ----------------------->";
        echo "$text" |sed -E "s/\n//g";
done;
