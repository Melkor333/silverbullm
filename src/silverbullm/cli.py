import time
from pathlib import Path

import click

from .agent import DeepAgent
from .chat import ChatClient
from .gitdir import GitDir
from .index_agent import INDEX_FILE, IndexAgent
from .link_agent import LinkAgent
from .log import LOG_NAME, Source, now, update_log
from .sync import SNAPSHOT_FILE, Remote, Sync, SyncStatus


def _changed(results: list[tuple[str, SyncStatus]]) -> list[tuple[str, SyncStatus]]:
    return [
        (path, status)
        for path, status in results
        if status in (SyncStatus.NEW, SyncStatus.UPDATED, SyncStatus.EDITED, SyncStatus.CONFLICT)
        and path != LOG_NAME
        and path != INDEX_FILE
        and not path.startswith("diffs/")
    ]


@click.command()
@click.argument(
    "directory",
    type=click.Path(exists=True, file_okay=False, path_type=Path),
)
@click.option(
    "--server",
    required=True,
    envvar="SILVERBULLET_SERVER",
    help="SilverBullet server URL (can also be set via SILVERBULLET_SERVER env var).",
)
@click.option(
    "--token",
    envvar="SILVERBULLET_TOKEN",
    help="Authentication token (can also be set via SILVERBULLET_TOKEN env var).",
)
@click.option(
    "--model",
    default="ollama:qwen3.5:4b",
    show_default=True,
    envvar="LLM_MODEL",
    help="LLM model name to use with the agent (can also be set via LLM_MODEL env var).",
)
@click.option(
    "--interval",
    type=int,
    default=60,
    show_default=True,
    help="Seconds between sync cycles.",
)
@click.option(
    "--once",
    is_flag=True,
    help="Sync once and exit.",
)
@click.option(
    "--verbose",
    is_flag=True,
    help="Enable verbose output.",
)
def main(directory: Path, server: str, token: str | None, model: str, interval: int, once: bool, verbose: bool):
    """Sync a SilverBullet space and auto-link changed files."""

    root = directory.resolve()
    snapshot = root / SNAPSHOT_FILE
    remote = Remote(server, token)
    sync_obj = Sync(root, remote, snapshot)
    agent = DeepAgent(root, model=model, verbose=verbose)
    link_agent = LinkAgent(agent)
    chat = ChatClient(model=model)
    index_agent = IndexAgent(root, chat)
    gd = GitDir(root)
    gd.snapshot()

    remote_changes = True

    while True:
        click.echo("Syncing with remote …")
        results = sync_obj.sync()

        changed_files = [p for p, s in results if s != SyncStatus.UNCHANGED]
        if changed_files:
            update_log(
                root,
                Source.SYNC,
                "Synced with remote",
                "\n".join(f"- {p}: {s.value}" for p, s in results if s != SyncStatus.UNCHANGED),
                now(),
            )

        changes = _changed(results)

        if changes:
            click.echo(f"{len(changes)} changed file(s), linking …")
            link_output = link_agent.invoke(changes)

            link_ts = now()
            gd.diff(link_ts)
            update_log(
                root,
                link_agent.source(),
                "Linked files",
                "\n".join(f"- {p}: {s.value}" for p, s in changes) + f"\n\n{link_output}",
                link_ts,
            )

            click.echo("Uploading linked files …")
            results = sync_obj.sync()

            changed_files = [p for p, s in results if s != SyncStatus.UNCHANGED]
            if changed_files:
                update_log(
                    root,
                    Source.SYNC,
                    "Uploaded linked files",
                    "\n".join(f"- {p}: {s.value}" for p, s in results if s != SyncStatus.UNCHANGED),
                    now(),
                )

            click.echo(f"Indexing …")
            index_output = index_agent.invoke(changes)
            index_ts = now()
            gd.diff(index_ts)
            update_log(
                root,
                index_agent.source(),
                "Indexed files",
                index_output,
                index_ts,
            )

            remote_changes = any(
                status
                in (SyncStatus.NEW, SyncStatus.UPDATED, SyncStatus.EDITED, SyncStatus.CONFLICT)
                for _, status in results
            )
        else:
            remote_changes = False

        if remote_changes:
            click.echo(f"Remote changes detected, re-syncing …")
        elif once:
            click.echo("Sync complete.")
            break
        else:
            click.echo(f"Sleeping {interval}s …")
            time.sleep(interval)
            remote_changes = True


if __name__ == "__main__":
    main()
