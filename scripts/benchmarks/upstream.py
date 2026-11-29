"""Read a pinned upstream scoring function with its original numerical implementation."""
import ast
import subprocess

import numpy as np

TWIN = "4bbe122db2dd2c9221a866318e7667aa419c5664"
DOJO = "c3af1ac6ad7302c0c09d17f4b050fd3a5c68c921"


def predicate(repo, commit, file, cls, method):
    # Read precisely the upstream function, without importing the RGB renderer.
    source = subprocess.check_output(["git", "-C", repo, "show", f"{commit}:{file}"], text=True)
    class_node = next(n for n in ast.parse(source).body if isinstance(n, ast.ClassDef) and n.name == cls)
    node = next(n for n in class_node.body if isinstance(n, ast.FunctionDef) and n.name == method)
    scope = {"np": np}
    exec(compile(ast.Module(body=[node], type_ignores=[]), file, "exec"), scope)
    return scope[method]
