#!/usr/bin/env python3
import os
import re
import argparse
from pathlib import Path


def find_relative_imports(directory, package_name='bbpanel_watch', mode='rel'):
    """
    Finds potential relative imports or removes package name from imports.

    Args:
        directory: Directory to search recursively
        package_name: The top-level package name to use for absolute imports
        mode: 'rel' for relative imports, 'remove' for removing package name

    Returns:
        A list of tuples (file_path, line_number, line_content, suggested_fix)
    """
    results = []
    internal_modules = set()

    # Build a set of all Python modules in the package
    for root, _, files in os.walk(directory):
        for file in files:
            if file.endswith('.py'):
                rel_path = os.path.relpath(root, directory)
                if rel_path == '.':
                    module = file[:-3]  # Remove .py extension
                else:
                    module = rel_path.replace(os.sep, '.')
                internal_modules.add(module)

    # Add directory names as potential module names
    for root, dirs, _ in os.walk(directory):
        for dir_name in dirs:
            if os.path.isfile(os.path.join(root, dir_name, '__init__.py')):
                rel_path = os.path.relpath(os.path.join(root, dir_name), directory)
                module = rel_path.replace(os.sep, '.')
                internal_modules.add(module)

    # Regular expression to find imports
    import_re = re.compile(r'^(?:from\s+(\S+)\s+import|import\s+(\S+))')

    # Walk through the files
    for root, _, files in os.walk(directory):
        for file in files:
            if file.endswith('.py'):
                file_path = os.path.join(root, file)
                rel_file_path = os.path.relpath(file_path, directory)

                # Calculate the current module path
                if os.path.basename(file_path) == '__init__.py':
                    current_module = os.path.dirname(rel_file_path).replace(os.sep, '.')
                else:
                    current_module = os.path.splitext(rel_file_path)[0].replace(os.sep, '.')

                with open(file_path, 'r') as f:
                    for i, line in enumerate(f, 1):
                        line = line.strip()
                        match = import_re.match(line)
                        if match:
                            module_name = match.group(1) or match.group(2)

                            # Split by comma for multi-imports
                            for module_part in module_name.split(','):
                                module_part = module_part.strip()

                                # Skip empty parts, common standard library modules, and relative imports with dots
                                if (not module_part or
                                        module_part.startswith('.') or
                                        module_part in ['os', 'sys', 're', 'json', 'datetime', 'time', 'pathlib',
                                                        'typing', 'collections', 'logging', 'csv', 'random',
                                                        'math', 'hashlib', 'uuid', 'urllib', 'socket', 'shutil']):
                                    continue

                                if mode == 'rel':
                                    # Check if this looks like it could be a relative import
                                    parts = module_part.split('.')
                                    first_part = parts[0]

                                    potential_match = False
                                    for mod in internal_modules:
                                        if mod == first_part or mod.startswith(f"{first_part}."):
                                            potential_match = True
                                            break

                                    if potential_match:
                                        # Build the absolute import path
                                        if 'from' in line and 'import' in line:
                                            # It's a 'from X import Y' statement
                                            suggested_import = f"from {package_name}.{module_part} import"
                                            suggested_line = line.replace(f"from {module_part} import", suggested_import)
                                        else:
                                            # It's an 'import X' statement
                                            suggested_import = f"import {package_name}.{module_part}"
                                            suggested_line = line.replace(f"import {module_part}", suggested_import)
                                        results.append((file_path, i, line, suggested_line))
                                elif mode == 'remove':
                                    if module_part.startswith(package_name + '.'):
                                        new_module_part = module_part[len(package_name + '.'):]
                                        if 'from' in line and 'import' in line:
                                            suggested_line = line.replace(f"from {module_part} import", f"from {new_module_part} import")
                                        else:
                                            suggested_line = line.replace(f"import {module_part}", f"import {new_module_part}")
                                        results.append((file_path, i, line, suggested_line))
    return results



def fix_imports(directory, package_name='bbpanel_watch', dry_run=True, mode='rel'):
    """
    Find and optionally fix relative imports or remove package name.

    Args:
        directory: Directory to process
        package_name: The top-level package name
        dry_run: If True, only report changes without making them
        mode: 'rel' for relative imports, 'remove' for removing package name

    Returns:
        List of performed or suggested changes
    """
    changes = []

    # Find potential issues
    issues = find_relative_imports(directory, package_name, mode)

    if dry_run:
        return issues

    # Group changes by file
    file_changes = {}
    for file_path, line_number, old_line, new_line in issues:
        if file_path not in file_changes:
            file_changes[file_path] = []
        file_changes[file_path].append((line_number, old_line, new_line))

    # Process each file
    for file_path, file_issues in file_changes.items():
        with open(file_path, 'r') as f:
            lines = f.readlines()

        # Apply changes from bottom to top to avoid line number shifting
        file_issues.sort(reverse=True)

        for line_number, old_content, new_content in file_issues:
            # Line numbers are 1-based, list indices are 0-based
            if lines[line_number - 1].strip() == old_content:
                lines[line_number - 1] = lines[line_number - 1].replace(old_content, new_content)
                changes.append((file_path, line_number, old_content, new_content))

        # Write back the file
        with open(file_path, 'w') as f:
            f.writelines(lines)

    return changes



def main():
    parser = argparse.ArgumentParser(description='Find and fix/remove imports in a Python package')
    parser.add_argument('directory', help='Directory to process')
    parser.add_argument('--package', default='bbpanel_watch', help='Top-level package name (default: bbpanel_watch)')
    parser.add_argument('--fix', action='store_true', help='Fix the imports (default: dry run)')
    parser.add_argument('--mode', choices=['rel', 'remove'], default='rel',
                        help="Mode of operation: 'rel' for relative imports, 'remove' for removing package name (default: 'rel')")
    args = parser.parse_args()

    if not os.path.isdir(args.directory):
        print(f"Error: {args.directory} is not a directory")
        return 1

    print(f"Analyzing {args.directory} for import issues in {args.mode} mode...")

    if args.fix:
        changes = fix_imports(args.directory, args.package, dry_run=False, mode=args.mode)
        action = "Fixed"
    else:
        changes = fix_imports(args.directory, args.package, dry_run=True, mode=args.mode)
        action = "Found potential"

    print(f"{action} {len(changes)} import issues:")

    last_file = None
    for file_path, line_number, old_line, new_line in changes:
        if file_path != last_file:
            rel_path = os.path.relpath(file_path)
            print(f"\n{rel_path}:")
            last_file = file_path

        print(f"  Line {line_number}:")
        print(f"    - {old_line}")
        print(f"    + {new_line}")

    if not args.fix and changes:
        print("\nRun with --fix to apply these changes")


if __name__ == "__main__":
    main()
