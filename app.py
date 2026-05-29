import os
import re
import uuid
from functools import wraps

from flask import Flask, render_template, redirect, url_for, flash, request
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from flask_ckeditor import CKEditor, upload_fail, upload_success
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import or_
from werkzeug.utils import secure_filename

from config import Config
from models import db, User, Post, Comment, About
from forms import LoginForm, RegisterForm, PostForm, CommentForm

app = Flask(__name__)
app.config.from_object(Config)

os.makedirs(app.config['UPLOADED_PATH'], exist_ok=True)

db.init_app(app)
csrf = CSRFProtect(app)
ckeditor = CKEditor(app)

login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message = '请先登录'
login_manager.login_message_category = 'warning'

ALLOWED_IMAGE = {'png', 'jpg', 'jpeg', 'gif'}


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated:
            flash('请先登录', 'warning')
            return redirect(url_for('login'))
        if not (current_user.is_admin or current_user.username == 'admin'):
            flash('无权限访问后台', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated


def strip_html(html_text):
    text = re.sub(r'<[^>]+>', '', html_text or '')
    return text.replace('&nbsp;', ' ').strip()


def parse_tags(tags_str):
    if not tags_str:
        return []
    return [t.strip() for t in tags_str.split(',') if t.strip()]


def tag_filter_query(tag_name):
    return or_(
        Post.tags == tag_name,
        Post.tags.like(tag_name + ',%'),
        Post.tags.like('%,' + tag_name + ',%'),
        Post.tags.like('%,' + tag_name),
    )


@app.context_processor
def inject_helpers():
    return dict(parse_tags=parse_tags)


@app.route('/upload', methods=['POST'])
@csrf.exempt
def upload():
    f = request.files.get('upload')
    if not f or not f.filename:
        return upload_fail(message='没有选择文件')
    ext = f.filename.rsplit('.', 1)[-1].lower() if '.' in f.filename else ''
    if ext not in ALLOWED_IMAGE:
        return upload_fail(message='只支持 png、jpg、jpeg、gif 图片')
    name = secure_filename(f.filename)
    if not name or '.' not in name:
        name = '{}.{}'.format(uuid.uuid4().hex[:12], ext)
    f.save(os.path.join(app.config['UPLOADED_PATH'], name))
    img_url = url_for('static', filename='uploads/' + name, _external=True)
    return upload_success(url=img_url)


@app.route('/')
def index():
    page = request.args.get('page', 1, type=int)
    pagination = Post.query.order_by(Post.timestamp.desc()).paginate(
        page=page, per_page=app.config['POSTS_PER_PAGE'], error_out=False
    )
    return render_template('index.html', pagination=pagination, strip_html=strip_html)


@app.route('/about')
def about():
    page = About.query.first()
    if page is None:
        flash('关于页面尚未初始化，请先执行 flask init-db', 'warning')
        return redirect(url_for('index'))
    return render_template('about.html', page=page)


@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    form = RegisterForm()
    if form.validate_on_submit():
        user = User(username=form.username.data, email=form.email.data)
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()
        flash('注册成功，请登录', 'success')
        return redirect(url_for('login'))
    return render_template('user/register.html', form=form)


@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        if user is None or not user.check_password(form.password.data):
            flash('用户名或密码错误', 'danger')
        else:
            login_user(user)
            flash('登录成功', 'success')
            next_page = request.args.get('next')
            return redirect(next_page or url_for('index'))
    return render_template('user/login.html', form=form)


@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('已退出登录', 'info')
    return redirect(url_for('index'))


@app.route('/post/new', methods=['GET', 'POST'])
@login_required
def new_post():
    form = PostForm()
    if form.validate_on_submit():
        post = Post(
            title=form.title.data,
            category=form.category.data,
            tags=form.tags.data or '',
            body=form.body.data,
            author_id=current_user.id
        )
        db.session.add(post)
        db.session.commit()
        flash('文章发布成功', 'success')
        return redirect(url_for('post_detail', post_id=post.id))
    return render_template('post/edit.html', form=form, title='发布文章')


@app.route('/post/<int:post_id>', methods=['GET', 'POST'])
def post_detail(post_id):
    post = Post.query.get_or_404(post_id)
    form = CommentForm()
    if request.method == 'POST':
        if not current_user.is_authenticated:
            flash('登录后可以发表评论', 'warning')
            return redirect(url_for('login', next=request.path))
        if form.validate_on_submit():
            comment = Comment(
                body=form.body.data,
                post_id=post.id,
                author_id=current_user.id
            )
            db.session.add(comment)
            db.session.commit()
            flash('评论发表成功', 'success')
            return redirect(url_for('post_detail', post_id=post.id))
    comments = post.comments.order_by(Comment.timestamp.asc()).all()
    return render_template('post/detail.html', post=post, form=form, comments=comments)


@app.route('/post/<int:post_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_post(post_id):
    post = Post.query.get_or_404(post_id)
    if post.author_id != current_user.id and not current_user.is_admin:
        flash('只能编辑自己的文章', 'danger')
        return redirect(url_for('post_detail', post_id=post_id))
    form = PostForm(obj=post)
    if form.validate_on_submit():
        post.title = form.title.data
        post.category = form.category.data
        post.tags = form.tags.data or ''
        post.body = form.body.data
        db.session.commit()
        flash('文章已更新', 'success')
        return redirect(url_for('post_detail', post_id=post.id))
    return render_template('post/edit.html', form=form, title='编辑文章', post=post)


@app.route('/post/<int:post_id>/delete', methods=['POST'])
@login_required
def delete_post(post_id):
    post = Post.query.get_or_404(post_id)
    if post.author_id != current_user.id and not current_user.is_admin:
        flash('只能删除自己的文章', 'danger')
        return redirect(url_for('post_detail', post_id=post_id))
    db.session.delete(post)
    db.session.commit()
    flash('文章已删除', 'info')
    return redirect(url_for('index'))


@app.route('/category/<category_name>')
def category_posts(category_name):
    page = request.args.get('page', 1, type=int)
    pagination = Post.query.filter_by(category=category_name).order_by(
        Post.timestamp.desc()
    ).paginate(page=page, per_page=app.config['POSTS_PER_PAGE'], error_out=False)
    return render_template('index.html', pagination=pagination, category_name=category_name,
                           strip_html=strip_html)


@app.route('/tag/<tag_name>')
def tag_posts(tag_name):
    page = request.args.get('page', 1, type=int)
    pagination = Post.query.filter(tag_filter_query(tag_name)).order_by(
        Post.timestamp.desc()
    ).paginate(page=page, per_page=app.config['POSTS_PER_PAGE'], error_out=False)
    return render_template('index.html', pagination=pagination, tag_name=tag_name,
                           strip_html=strip_html)


@app.route('/search')
def search():
    q = request.args.get('q', '').strip()
    page = request.args.get('page', 1, type=int)
    if not q:
        flash('请输入搜索关键词', 'warning')
        return redirect(url_for('index'))
    keyword = '%{}%'.format(q)
    query = Post.query.filter(or_(Post.title.like(keyword), Post.body.like(keyword))).order_by(
        Post.timestamp.desc()
    )
    pagination = query.paginate(page=page, per_page=app.config['POSTS_PER_PAGE'], error_out=False)
    return render_template('index.html', pagination=pagination, search_q=q, strip_html=strip_html)


@app.route('/admin')
@admin_required
def admin_index():
    users = User.query.order_by(User.id).all()
    posts = Post.query.order_by(Post.timestamp.desc()).all()
    return render_template('admin/index.html', users=users, posts=posts)


@app.cli.command('init-db')
def init_db_command():
    """初始化数据库"""
    db.create_all()
    admin = User.query.filter_by(username='admin').first()
    if admin is None:
        admin = User(username='admin', email='admin@example.com', is_admin=True)
        admin.set_password('admin123')
        db.session.add(admin)
        print('已创建管理员账号 admin / admin123')
    else:
        print('管理员账号已存在')

    if About.query.first() is None:
        about = About(
            title='关于我',
            content='本系统是基于 Flask 开发的个人笔记博客系统，用于课程作业展示。'
        )
        db.session.add(about)
        print('已创建默认关于我页面')

    db.session.commit()
    print('数据库初始化完成')
    print('若表结构有变化，请先删除旧 blog.db 再重新执行本命令')


if __name__ == '__main__':
    app.run(debug=True)
