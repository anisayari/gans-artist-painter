# Art catalogue

`catalog.csv` contains 51,459 records with 5,644 distinct author labels,
including 32,112 paintings. Each row describes a work in the
[Web Gallery of Art](https://www.wga.hu/). The links point to catalogue
pages. Images and image licences are outside this dataset.

## Prepare a training manifest

Python 3.8+ is sufficient. All operations run offline.

```sh
python catalog.py
python catalog.py --form painting --school Italian --output italian-paintings.csv
python -m unittest -v
```

The first command validates the original UTF-8 BOM, semicolon-separated
export's columns, checks rows for missing or extra fields and duplicate
URLs and unterminated quoted fields, and prints counts. The second writes a **new**, comma-separated
UTF-8 CSV with the original 11 columns and a `split` column. Existing files
are preserved. The exporter streams rows to a temporary file in the output
directory, including when a filter is active. It publishes the manifest
only after checking the whole catalogue. The destination filesystem must
support hard links. An interrupted export can be retried with the same
name if the destination does not yet exist.

The split groups rows by the normalized `AUTHOR` label. A stable SHA-256
bucket selects roughly 10% of labels for validation. Adjust this with
`--validation-percent`. This guards against seeing the same label in both
splits, even after filtering or reordering. Aliases, collective labels and
multiple views of a work may still require manual review. Counts of works
can differ substantially from the requested percentage of labels.
