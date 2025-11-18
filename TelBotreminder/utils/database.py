from sqlalchemy import create_engine, Column, Integer, String, DateTime, Boolean, func
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime
import pytz

from config import DATABASE_URL, TIMEZONE

# Create SQLAlchemy engine and session
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class Reminder(Base):
    """Database model for reminders"""
    __tablename__ = 'reminders'
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, index=True)
    chat_id = Column(Integer)
    text = Column(String)
    reminder_time = Column(DateTime)
    is_recurring = Column(Boolean, default=False)
    recurring_interval = Column(String, nullable=True)  # e.g., '1d', '1w', '1m'
    created_at = Column(DateTime, server_default=func.now())
    is_active = Column(Boolean, default=True)

# Create tables
Base.metadata.create_all(bind=engine)

def get_db():
    """Dependency to get DB session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def add_reminder(db, user_id: int, chat_id: int, text: str, 
                reminder_time: datetime, is_recurring: bool = False, 
                recurring_interval: str = None) -> Reminder:
    """Add a new reminder to the database"""
    reminder = Reminder(
        user_id=user_id,
        chat_id=chat_id,
        text=text,
        reminder_time=reminder_time,
        is_recurring=is_recurring,
        recurring_interval=recurring_interval
    )
    db.add(reminder)
    db.commit()
    db.refresh(reminder)
    return reminder

def get_user_reminders(db, user_id: int):
    """Get all active reminders for a user"""
    return db.query(Reminder).filter(
        Reminder.user_id == user_id,
        Reminder.is_active == True
    ).order_by(Reminder.reminder_time).all()

def delete_reminder(db, reminder_id: int, user_id: int) -> bool:
    """Delete a reminder by ID"""
    reminder = db.query(Reminder).filter(
        Reminder.id == reminder_id,
        Reminder.user_id == user_id
    ).first()
    
    if reminder:
        db.delete(reminder)
        db.commit()
        return True
    return False

def get_due_reminders(db):
    """Get all reminders that are due"""
    now = datetime.now(pytz.timezone(TIMEZONE))
    return db.query(Reminder).filter(
        Reminder.reminder_time <= now,
        Reminder.is_active == True
    ).all()

def update_recurring_reminder(db, reminder: Reminder):
    """Update the next occurrence time for a recurring reminder"""
    if not reminder.is_recurring or not reminder.recurring_interval:
        return
    
    # Parse interval (e.g., '1d' for 1 day, '1w' for 1 week, '1m' for 1 month)
    interval = reminder.recurring_interval
    value = int(interval[:-1])
    unit = interval[-1]
    
    # Calculate next reminder time
    next_time = reminder.reminder_time
    if unit == 'd':
        next_time = next_time.replace(day=next_time.day + value)
    elif unit == 'w':
        next_time = next_time.replace(day=next_time.day + (7 * value))
    elif unit == 'm':
        # Handle month rollover
        new_month = next_time.month + value
        year = next_time.year + (new_month - 1) // 12
        month = (new_month - 1) % 12 + 1
        next_time = next_time.replace(year=year, month=month)
    
    # Update the reminder time
    reminder.reminder_time = next_time
    db.commit()
