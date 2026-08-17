from ticketcrew.adapters.ticket_md import load_ticket_file


def test_load_markdown_ticket():
    from pathlib import Path

    path = Path(__file__).resolve().parents[1] / "examples" / "tickets" / "discount.md"
    ticket = load_ticket_file(path)
    assert ticket.id == "BUG-1"
    assert "apply_discount" in ticket.title
    assert ticket.test_command.startswith("python")
    assert len(ticket.acceptance) == 3
