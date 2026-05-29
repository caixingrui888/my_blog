from flask_wtf import FlaskForm
from flask_ckeditor import CKEditorField
from wtforms import StringField, PasswordField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Email, EqualTo, ValidationError, Length

from models import User


class LoginForm(FlaskForm):
    username = StringField('用户名', validators=[DataRequired(message='请输入用户名')])
    password = PasswordField('密码', validators=[DataRequired(message='请输入密码')])
    submit = SubmitField('登录')


class RegisterForm(FlaskForm):
    username = StringField('用户名', validators=[DataRequired(message='请输入用户名'), Length(2, 20)])
    email = StringField('邮箱', validators=[DataRequired(message='请输入邮箱'), Email(message='邮箱格式不正确')])
    password = PasswordField('密码', validators=[DataRequired(message='请输入密码'), Length(6, 32)])
    password2 = PasswordField('确认密码', validators=[
        DataRequired(message='请再次输入密码'),
        EqualTo('password', message='两次密码不一致')
    ])
    submit = SubmitField('注册')

    def validate_username(self, field):
        if User.query.filter_by(username=field.data).first():
            raise ValidationError('该用户名已被注册')

    def validate_email(self, field):
        if User.query.filter_by(email=field.data).first():
            raise ValidationError('该邮箱已被注册')


class PostForm(FlaskForm):
    title = StringField('标题', validators=[DataRequired(message='请输入标题')])
    category = StringField('分类', validators=[DataRequired(message='请输入分类')], default='随笔')
    tags = StringField('标签', default='', description='多个标签用英文逗号分隔')
    body = CKEditorField('正文', validators=[DataRequired(message='请输入正文')])
    submit = SubmitField('保存')


class CommentForm(FlaskForm):
    body = TextAreaField('评论', validators=[DataRequired(message='请输入评论内容')])
    submit = SubmitField('发表评论')
