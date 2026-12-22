import sys
import zipfile

with zipfile.ZipFile(sys.argv[1]) as source, zipfile.ZipFile(sys.argv[2], "w") as target:
    for entry in source.infolist():
        data = source.read(entry)
        entry.compress_type = zipfile.ZIP_STORED
        target.writestr(entry, data)
