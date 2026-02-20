#!/usr/bin/env python3
"""AmEx Statement Receipt Generator.

Usage:
    python main.py statement.pdf
"""

import sys
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
from rich.table import Table

from config import RECEIPTS_DIR
from parse_statement import extract_text, parse_charges
from generate_receipt import generate_receipt_data
from renderers import render_text, render_pdf, render_image
from utils import make_filepath, write_summary_csv, load_summary_csv, load_existing_files

console = Console()


def process_charge(charge: dict, client: OpenAI, receipts_dir: Path, used_names: set) -> dict | None:
    """Generate and render a receipt for a single charge. Returns summary row or None on error."""
    try:
        receipt_data = generate_receipt_data(charge, client=client)
    except Exception as e:
        console.print(f"  [yellow]Warning:[/yellow] Could not generate receipt for {charge['description']}: {e}")
        return None

    receipt_type = receipt_data.get("type", "text")
    style = receipt_data.get("style", "thermal")

    ext_map = {"text": "txt", "pdf": "pdf", "image": "jpg"}
    ext = ext_map.get(receipt_type, "txt")

    # Add date to receipt_data for renderer use
    receipt_data["date"] = charge["date"]

    vendor = receipt_data.get("vendor_name", charge["description"])
    filepath = make_filepath(receipts_dir, vendor, charge["date"], ext, used_names)

    try:
        if receipt_type == "text":
            render_text(receipt_data, filepath)
        elif receipt_type == "pdf":
            render_pdf(receipt_data, filepath)
        elif receipt_type == "image":
            render_image(receipt_data, filepath, style=style)
        else:
            render_text(receipt_data, filepath)
    except Exception as e:
        console.print(f"  [yellow]Warning:[/yellow] Render failed for {vendor}: {e}")
        return None

    return {
        "date": charge["date"],
        "description": charge["description"],
        "amount": charge["amount"],
        "receipt_file": filepath.name,
        "receipt_type": receipt_type,
    }


def main():
    if len(sys.argv) < 2:
        console.print("[red]Usage:[/red] python main.py statement.pdf")
        sys.exit(1)

    pdf_path = sys.argv[1]
    if not Path(pdf_path).exists():
        console.print(f"[red]Error:[/red] File not found: {pdf_path}")
        sys.exit(1)

    load_dotenv()
    client = OpenAI()  # reads OPENAI_API_KEY from env

    receipts_dir = RECEIPTS_DIR
    receipts_dir.mkdir(exist_ok=True)

    console.rule("[bold blue]AmEx Statement Receipt Generator")

    # Step 1: Parse the PDF
    console.print(f"\n[cyan]Extracting text from[/cyan] {pdf_path}...")
    try:
        raw_text = extract_text(pdf_path)
    except Exception as e:
        console.print(f"[red]Error reading PDF:[/red] {e}")
        sys.exit(1)

    if not raw_text.strip():
        console.print("[red]Error:[/red] No text extracted from PDF. Is it a scanned image?")
        sys.exit(1)

    console.print("[cyan]Parsing charges with GPT-4o...[/cyan]")
    try:
        charges = parse_charges(raw_text, client=client)
    except Exception as e:
        console.print(f"[red]Error parsing charges:[/red] {e}")
        sys.exit(1)

    if not charges:
        console.print("[yellow]No charges found in statement.[/yellow]")
        sys.exit(0)

    console.print(f"  Found [bold]{len(charges)}[/bold] charge(s)")

    # Step 2: Idempotency — skip already-processed charges
    already_processed = load_summary_csv(receipts_dir)
    used_names = load_existing_files(receipts_dir)

    pending = []
    skipped = 0
    for charge in charges:
        key = (charge["description"], charge["date"], float(charge["amount"]))
        if key in already_processed:
            skipped += 1
        else:
            pending.append(charge)

    if skipped:
        console.print(f"  Skipping [dim]{skipped}[/dim] already-processed charge(s)")
    console.print(f"  Processing [bold]{len(pending)}[/bold] new charge(s)\n")

    if not pending:
        console.print("[green]All charges already processed. Nothing to do.[/green]")
        sys.exit(0)

    # Step 3: Generate receipts
    summary_rows = []

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        console=console,
    ) as progress:
        task = progress.add_task("Generating receipts...", total=len(pending))

        for charge in pending:
            desc = charge["description"][:40]
            progress.update(task, description=f"[cyan]{desc}[/cyan]")
            row = process_charge(charge, client, receipts_dir, used_names)
            if row:
                summary_rows.append(row)
            progress.advance(task)

    # Step 4: Write CSV
    if summary_rows:
        write_summary_csv(receipts_dir, summary_rows)

    # Step 5: Final summary table
    console.print()
    console.rule("[bold green]Summary")

    table = Table(show_header=True, header_style="bold magenta")
    table.add_column("Date", style="dim", width=12)
    table.add_column("Description", width=32)
    table.add_column("Amount", justify="right", width=10)
    table.add_column("File", width=36)
    table.add_column("Type", width=7)

    type_style = {"text": "cyan", "pdf": "blue", "image": "green"}
    for row in summary_rows:
        style = type_style.get(row["receipt_type"], "white")
        table.add_row(
            row["date"],
            row["description"][:32],
            f"${row['amount']:.2f}",
            row["receipt_file"],
            f"[{style}]{row['receipt_type']}[/{style}]",
        )

    console.print(table)
    console.print(f"\n[green]Done![/green] {len(summary_rows)} receipt(s) saved to [bold]{receipts_dir}/[/bold]")


if __name__ == "__main__":
    main()
