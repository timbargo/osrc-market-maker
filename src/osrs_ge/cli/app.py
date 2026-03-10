import typer

from osrs_ge.cli.commands.flips import flips
from osrs_ge.cli.commands.history import backtest_cmd, consistent, history
from osrs_ge.cli.commands.info import info
from osrs_ge.cli.commands.watch import watch

app = typer.Typer(
    name="ge",
    help="OSRS Grand Exchange market-making tool",
    no_args_is_help=True,
)

app.command(name="flips")(flips)
app.command(name="info")(info)
app.command(name="watch")(watch)
app.command(name="history")(history)
app.command(name="consistent")(consistent)
app.command(name="backtest")(backtest_cmd)


if __name__ == "__main__":
    app()
