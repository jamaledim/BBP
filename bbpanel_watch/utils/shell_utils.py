import subprocess
import logging

def run_command_in_bash(command, read_line=True, timeout=14400):
    """
    Runs a command in the Bash shell.

    Args:
        command (str): The command to execute.
        read_line (bool, optional): If True, returns the output as a list of lines.
            If False, returns the raw output string. Defaults to True.
        timeout (int, optional): Maximum seconds to wait for the command.
            Defaults to 14400 (4 hours). Set to None for no timeout.

    Returns:
        list or str or bool: The output of the command, split into lines if
        `read_line` is True, the raw output string if `read_line` is False,
        or False if the command failed or an exception occurred.
    """
    try:
        logging.info(f"Running command: {command}")
        result = subprocess.run(
            ["bash", "-c", command],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        if result.returncode != 0:
            logging.error(f"Command failed: {result.stderr}")
            return False

        output = result.stdout.strip()
        return output.splitlines() if read_line else output

    except subprocess.TimeoutExpired:
        logging.error(f"Command timed out after {timeout}s: {command}")
        return False
    except Exception as e:
        logging.exception(f"Exception occurred while running command: {e}")
        return False
