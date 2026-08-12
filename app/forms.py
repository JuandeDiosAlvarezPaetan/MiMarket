from flask_wtf import FlaskForm
from flask_wtf.file import FileField
from wtforms import BooleanField, DateField, DecimalField, IntegerField, PasswordField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length, NumberRange, Optional, Regexp


EMAIL_FORMAT = Regexp(
    r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    message="Introduce un correo válido.",
)


class LoginForm(FlaskForm):
    correo = StringField("Correo", validators=[DataRequired(), EMAIL_FORMAT, Length(max=180)])
    password = PasswordField("Contraseña", validators=[DataRequired()])
    submit = SubmitField("Ingresar")


class ProductForm(FlaskForm):
    codigo = StringField("Código", validators=[DataRequired(), Length(max=80)])
    codigo_barras = StringField("Código de barras", validators=[Optional(), Length(max=100)])
    nombre = StringField("Nombre", validators=[DataRequired(), Length(max=180)])
    categoria_id = SelectField("Categoría", coerce=int, validators=[DataRequired()])
    descripcion = TextAreaField("Descripción", validators=[Optional(), Length(max=1000)])
    precio_compra = DecimalField("Precio de compra", validators=[DataRequired(), NumberRange(min=0)], places=2)
    precio_venta = DecimalField("Precio de venta", validators=[DataRequired(), NumberRange(min=0)], places=2)
    stock_minimo = IntegerField("Stock mínimo", validators=[DataRequired(), NumberRange(min=0)])
    fecha_vencimiento = DateField("Fecha de vencimiento", validators=[Optional()])
    imagen = FileField("Imagen del producto")
    submit = SubmitField("Guardar")


class MovementForm(FlaskForm):
    tipo = SelectField("Tipo", choices=[("entrada", "Entrada"), ("salida", "Salida"), ("ajuste", "Ajuste")], validators=[DataRequired()])
    cantidad = IntegerField("Cantidad", validators=[DataRequired(), NumberRange(min=1)])
    motivo = TextAreaField("Motivo", validators=[DataRequired(), Length(max=500)])
    submit = SubmitField("Registrar")


class UserForm(FlaskForm):
    nombres = StringField("Nombres", validators=[DataRequired(), Length(max=120)])
    apellidos = StringField("Apellidos", validators=[DataRequired(), Length(max=120)])
    correo = StringField("Correo", validators=[DataRequired(), EMAIL_FORMAT, Length(max=180)])
    rol_id = SelectField("Rol", coerce=int, validators=[DataRequired()])
    password = PasswordField("Contraseña", validators=[Optional()])
    submit = SubmitField("Guardar")


class NewUserForm(UserForm):
    password = PasswordField(
        "Contraseña temporal",
        validators=[
            DataRequired(message="La contraseña es obligatoria."),
            Length(min=8, message="La contraseña debe tener al menos 8 caracteres."),
            Regexp(r".*[A-Za-z].*", message="La contraseña debe incluir al menos una letra."),
            Regexp(r".*\d.*", message="La contraseña debe incluir al menos un número."),
        ],
    )


class PasswordForm(FlaskForm):
    password = PasswordField("Nueva contraseña", validators=[DataRequired()])
    submit = SubmitField("Restablecer")


class CategoryForm(FlaskForm):
    nombre = StringField("Nombre", validators=[DataRequired(), Length(max=120)])
    descripcion = TextAreaField("Descripción", validators=[Optional(), Length(max=500)])
    submit = SubmitField("Guardar")


class EmptyForm(FlaskForm):
    submit = SubmitField("Confirmar")
