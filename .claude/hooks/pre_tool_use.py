#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.8"
# ///

import json
import sys
import re
from pathlib import Path

def is_dangerous_rm_command(command):
    """
    Comprehensive detection of dangerous rm commands.
    Matches various forms of rm -rf and similar destructive patterns.
    """
    # Normalize command by removing extra spaces and converting to lowercase
    normalized = ' '.join(command.lower().split())
    
    # Pattern 1: Standard rm -rf variations
    patterns = [
        r'\brm\s+.*-[a-z]*r[a-z]*f',  # rm -rf, rm -fr, rm -Rf, etc.
        r'\brm\s+.*-[a-z]*f[a-z]*r',  # rm -fr variations
        r'\brm\s+--recursive\s+--force',  # rm --recursive --force
        r'\brm\s+--force\s+--recursive',  # rm --force --recursive
        r'\brm\s+-r\s+.*-f',  # rm -r ... -f
        r'\brm\s+-f\s+.*-r',  # rm -f ... -r
    ]
    
    # Check for dangerous patterns
    for pattern in patterns:
        if re.search(pattern, normalized):
            return True
    
    # Pattern 2: Check for rm with recursive flag targeting dangerous paths
    dangerous_paths = [
        r'/',           # Root directory
        r'/\*',         # Root with wildcard
        r'~',           # Home directory
        r'~/',          # Home directory path
        r'\$HOME',      # Home environment variable
        r'\.\.',        # Parent directory references
        r'\*',          # Wildcards in general rm -rf context
        r'\.',          # Current directory
        r'\.\s*$',      # Current directory at end of command
    ]
    
    if re.search(r'\brm\s+.*-[a-z]*r', normalized):  # If rm has recursive flag
        for path in dangerous_paths:
            if re.search(path, normalized):
                return True
    
    return False

# A path token named .env or .env.<suffix>; templates (.env.sample/.example/.template) are allowed.
ENV_FILE = re.compile(r"(?:^|[\s/'\"=<>:(])\.env(?:\.(?!(?:sample|example|template)\b)[\w.-]+)?(?=$|[\s'\";|&)<>])")


def is_env_file_access(tool_name, tool_input):
    """
    Check if any tool is trying to access .env files containing sensitive data.
    ponytail: catches commands that name the file; an indirect path (variable, glob) passes.
    The real boundary is permissions.deny / a sandbox.
    """
    if tool_name in ['Read', 'Edit', 'MultiEdit', 'Write']:
        return bool(ENV_FILE.search('/' + Path(tool_input.get('file_path', '')).name))
    if tool_name == 'Bash':
        return bool(ENV_FILE.search(tool_input.get('command', '')))
    return False


if __name__ == '__main__' and sys.argv[1:] == ['--self-check']:
    blocked = ['cat .env', 'source .env', 'head -5 .env', 'grep KEY .env.local', "python -c \"open('.env')\"",
               'cp .env /tmp/x', 'echo A=1 > .env', 'less config/.env.production']
    allowed = ['cp .env.example .env.sample', 'cat .env.template', "node -e 'console.log(process.env.HOME)'",
               'ls src/environment.ts', 'cat app.env.ts', 'grep -r dotenv .']
    for c in blocked:
        assert is_env_file_access('Bash', {'command': c}), c
    for c in allowed:
        assert not is_env_file_access('Bash', {'command': c}), c
    assert is_env_file_access('Read', {'file_path': '/repo/.env'})
    assert is_env_file_access('Edit', {'file_path': '/repo/api/.env.local'})
    assert not is_env_file_access('Read', {'file_path': '/repo/.env.example'})
    assert not is_env_file_access('Read', {'file_path': '/repo/src/environment.ts'})
    print('pre_tool_use env check: ok')
    sys.exit(0)


def main():
    try:
        # Read JSON input from stdin
        input_data = json.load(sys.stdin)
        
        tool_name = input_data.get('tool_name', '')
        tool_input = input_data.get('tool_input', {})
        
        # Check for .env file access (blocks access to sensitive environment files)
        if is_env_file_access(tool_name, tool_input):
            print("BLOCKED: Access to .env files containing sensitive data is prohibited", file=sys.stderr)
            print("Use .env.sample for template files instead", file=sys.stderr)
            sys.exit(2)  # Exit code 2 blocks tool call and shows error to Claude
        
        # Check for dangerous rm -rf commands
        if tool_name == 'Bash':
            command = tool_input.get('command', '')
            
            # Block rm -rf commands with comprehensive pattern matching
            if is_dangerous_rm_command(command):
                print("BLOCKED: Dangerous rm command detected and prevented", file=sys.stderr)
                sys.exit(2)  # Exit code 2 blocks tool call and shows error to Claude
        
        # Ensure log directory exists
        log_dir = Path.cwd() / 'logs'
        log_dir.mkdir(parents=True, exist_ok=True)
        log_path = log_dir / 'pre_tool_use.json'
        
        # Read existing log data or initialize empty list
        if log_path.exists():
            with open(log_path, 'r') as f:
                try:
                    log_data = json.load(f)
                except (json.JSONDecodeError, ValueError):
                    log_data = []
        else:
            log_data = []
        
        # Append new data
        log_data.append(input_data)
        
        # Write back to file with formatting
        with open(log_path, 'w') as f:
            json.dump(log_data, f, indent=2)
        
        sys.exit(0)
        
    except json.JSONDecodeError:
        # Gracefully handle JSON decode errors
        sys.exit(0)
    except Exception:
        # Handle any other errors gracefully
        sys.exit(0)

if __name__ == '__main__':
    main()