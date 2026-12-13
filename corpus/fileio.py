import os

def write_atomic(path, data):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp_path = path + ".tmp"

    with open(tmp_path, "wb") as f:
        f.write(data)

    os.replace(tmp_path, path)