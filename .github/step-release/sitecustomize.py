# Windows hands out a folder's files by name, Linux in any order, and the pipeline breaks ties by the order it reads them in.
import glob, os
_list, _glob, _walk = os.listdir, glob.glob, os.walk
os.listdir = lambda path='.': sorted(_list(path), key=lambda n: n.upper() if isinstance(n, str) else n)
glob.glob = lambda *a, **k: sorted(_glob(*a, **k), key=str.upper)
def walk(top, *a, **k):
    for root, dirs, files in _walk(top, *a, **k):
        dirs.sort(key=str.upper); files.sort(key=str.upper); yield root, dirs, files
os.walk = walk
