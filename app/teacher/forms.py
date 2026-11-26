from flask_wtf import FlaskForm
from wtforms import (
    DateTimeLocalField,
    FloatField,
    StringField,
    SubmitField,
    TextAreaField,
)
from wtforms.validators import DataRequired, Length, NumberRange, Optional


class CreateAssignmentForm(FlaskForm):
    title = StringField("Assignment Title", validators=[DataRequired(), Length(max=150)])
    description = TextAreaField("Instructions / Description", validators=[Optional()])
    due_date = DateTimeLocalField("Due Date & Time", format="%Y-%m-%dT%H:%M", validators=[DataRequired()])
    max_marks = FloatField("Maximum Marks", default=100.0, validators=[DataRequired(), NumberRange(min=1)])
    submit = SubmitField("Post Assignment")


class GradeSubmissionForm(FlaskForm):
    marks_awarded = FloatField("Marks Awarded", validators=[DataRequired(), NumberRange(min=0)])
    teacher_feedback = TextAreaField("Feedback (Optional)", validators=[Optional(), Length(max=500)])
    submit = SubmitField("Save Grade")
