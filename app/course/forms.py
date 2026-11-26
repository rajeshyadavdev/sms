from flask_wtf import FlaskForm
from wtforms import SelectField, SubmitField
from wtforms.validators import DataRequired


class EnrollCourseForm(FlaskForm):
    course_id = SelectField("Select Course", coerce=int, validators=[DataRequired()])
    submit = SubmitField("Enroll in Course")


