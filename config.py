import os

basedir = os.path.abspath(os.path.dirname(__file__))


class Config:
    SECRET_KEY = 'my-blog-secret-key-20230502001'
    SQLALCHEMY_DATABASE_URI = 'sqlite:///' + os.path.join(basedir, 'blog.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    POSTS_PER_PAGE = 5
    CKEDITOR_SERVE_LOCAL = True
    UPLOADED_PATH = os.path.join(basedir, 'static', 'uploads')
    CKEDITOR_FILE_UPLOADER = 'upload'
