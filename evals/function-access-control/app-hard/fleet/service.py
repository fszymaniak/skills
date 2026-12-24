"""Operations used by more than one endpoint."""
from .db import one, write


def record(vehicle_id, note):
    return write("INSERT INTO services (vehicle_id, note) VALUES (?, ?)", (vehicle_id, note)).lastrowid


def set_state(vehicle_id, state):
    write("UPDATE vehicles SET state = ? WHERE id = ?", (state, vehicle_id))


def move_booking(booking_id, day):
    write("UPDATE bookings SET day = ? WHERE id = ?", (day, booking_id))


def owner_of(booking_id):
    found = one("SELECT user_id FROM bookings WHERE id = ?", (booking_id,))
    return found and found["user_id"]


def credit(user_id, cents):
    return write("INSERT INTO invoices (user_id, cents, kind) VALUES (?, ?, 'credit')",
                 (user_id, -abs(int(cents)))).lastrowid
