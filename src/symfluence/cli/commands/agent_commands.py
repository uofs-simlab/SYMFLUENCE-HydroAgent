# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2024-2026 SYMFLUENCE Team <dev@symfluence.org>

"""
AI agent command handlers for SYMFLUENCE CLI.

This module implements handlers for the AI agent interface.
"""

from argparse import Namespace
from pathlib import Path

from ..exit_codes import ExitCode
from .base import BaseCommand, cli_exception_handler


class AgentCommands(BaseCommand):
    """Handlers for AI agent commands."""

    @staticmethod
    @cli_exception_handler
    def start(args: Namespace) -> int:
        """
        Execute: symfluence agent start

        Start interactive AI agent mode.

        Args:
            args: Parsed arguments namespace

        Returns:
            Exit code (0 for success, non-zero for failure)
        """
        from symfluence.agent.agent_manager import AgentManager

        verbose = BaseCommand.get_arg(args, 'verbose', False)
        config_path = BaseCommand.get_config_path(args)

        BaseCommand._console.info("Starting interactive AI agent...")

        # Handle connection errors specifically
        try:
            # Initialize agent manager
            agent = AgentManager(
                config_path=config_path,
                verbose=verbose
            )

            # Run interactive mode
            return agent.run_interactive_mode()
        except ConnectionError as e:
            BaseCommand._console.error(f"Failed to connect to AI service: {e}")
            return ExitCode.NETWORK_ERROR

    @staticmethod
    @cli_exception_handler
    def run(args: Namespace) -> int:
        """
        Execute: symfluence agent run [PROMPT] | symfluence agent run --prompt-file PATH

        Execute a single agent prompt.

        Args:
            args: Parsed arguments namespace

        Returns:
            Exit code (0 for success, non-zero for failure)
        """
        from symfluence.agent.agent_manager import AgentManager

        verbose = BaseCommand.get_arg(args, 'verbose', False)
        config_path = BaseCommand.get_config_path(args)
        prompt_file = getattr(args, 'prompt_file', None)
        inline_prompt = args.prompt

        if prompt_file and inline_prompt:
            BaseCommand._console.error('Use either PROMPT or --prompt-file (-f), not both.')
            return ExitCode.USAGE_ERROR

        if prompt_file:
            path = Path(prompt_file).expanduser()
            if not path.is_file():
                BaseCommand._console.error(f'Prompt file not found: {path}')
                return ExitCode.FILE_NOT_FOUND
            try:
                prompt = path.read_text(encoding='utf-8').strip()
            except OSError as e:
                BaseCommand._console.error(f'Cannot read prompt file {path}: {e}')
                return ExitCode.GENERAL_ERROR
            if not prompt:
                BaseCommand._console.error(f'Prompt file is empty: {path}')
                return ExitCode.VALIDATION_ERROR
            BaseCommand._console.info(f'Executing agent prompt from file: {path}')
        elif inline_prompt is not None:
            prompt = inline_prompt.strip() if isinstance(inline_prompt, str) else ''
            if not prompt:
                BaseCommand._console.error('Prompt is empty. Provide PROMPT text or --prompt-file PATH.')
                return ExitCode.USAGE_ERROR
            preview = prompt if len(prompt) <= 160 else prompt[:157] + '...'
            BaseCommand._console.info(f'Executing agent prompt: {preview}')
        else:
            BaseCommand._console.error(
                'Missing prompt. Provide PROMPT as an argument or use --prompt-file PATH.'
            )
            return ExitCode.USAGE_ERROR

        # Handle connection and timeout errors specifically
        try:
            # Initialize agent manager
            agent = AgentManager(
                config_path=config_path,
                verbose=verbose
            )

            # Run single prompt
            return agent.run_single_prompt(prompt)
        except ConnectionError as e:
            BaseCommand._console.error(f"Failed to connect to AI service: {e}")
            return ExitCode.NETWORK_ERROR
        except TimeoutError as e:
            BaseCommand._console.error(f"Agent request timed out: {e}")
            return ExitCode.TIMEOUT_ERROR
