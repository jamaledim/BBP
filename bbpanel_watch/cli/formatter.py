import argparse

class CustomHelpFormatter(argparse.HelpFormatter):
    def __init__(self, prog, indent_increment=4, max_help_position=30, width=80):
        super().__init__(prog, indent_increment, max_help_position, width)

    def _format_action(self, action):
        # Customize the formatting of actions here
        # For example, you could change how the help text appears
        if isinstance(action, argparse._StoreTrueAction):
            return f"{action.option_strings[0]}: {action.help}\n"
        
        else:
            return super()._format_action(action)
