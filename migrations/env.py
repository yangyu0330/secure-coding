import logging
from logging.config import fileConfig

from flask import current_app

from alembic import context

# 현재 사용하는 .ini 파일의 값을 제공하는 Alembic Config 객체다.
config = context.config

# Python 로깅 설정 파일을 해석해 로거를 구성한다.
fileConfig(config.config_file_name)
logger = logging.getLogger("alembic.env")


def get_engine():
    try:
        # Flask-SQLAlchemy 3 미만 및 Alchemical 호환 경로
        return current_app.extensions["migrate"].db.get_engine()
    except (TypeError, AttributeError):
        # Flask-SQLAlchemy 3 이상 호환 경로
        return current_app.extensions["migrate"].db.engine


def get_engine_url():
    try:
        return get_engine().url.render_as_string(hide_password=False).replace("%", "%%")
    except AttributeError:
        return str(get_engine().url).replace("%", "%%")


# 자동 생성을 지원하려면 모델의 MetaData 객체를 여기에 연결한다.
# from myapp import mymodel
# target_metadata = mymodel.Base.metadata
config.set_main_option("sqlalchemy.url", get_engine_url())
target_db = current_app.extensions["migrate"].db

# env.py에 필요한 다른 설정값도 같은 방식으로 가져올 수 있다.
# my_important_option = config.get_main_option("my_important_option")
# 기타 설정


def get_metadata():
    if hasattr(target_db, "metadatas"):
        return target_db.metadatas[None]
    return target_db.metadata


def run_migrations_offline():
    """오프라인 모드로 마이그레이션을 실행한다.

    Engine을 만들지 않고 URL만으로 컨텍스트를 구성한다.
    따라서 DBAPI가 없어도 스크립트를 생성할 수 있다.

    이 모드에서 context.execute() 호출은 전달된 문자열을
    스크립트 출력으로 내보낸다.

    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(url=url, target_metadata=get_metadata(), literal_binds=True)

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    """온라인 모드로 마이그레이션을 실행한다.

    Engine을 만들고 연결을 컨텍스트에 연결한다.

    """

    # 스키마 변경이 없을 때 빈 자동 마이그레이션이 생성되지 않도록 한다.
    # 참고: http://alembic.zzzcomputing.com/en/latest/cookbook.html
    def process_revision_directives(context, revision, directives):
        if getattr(config.cmd_opts, "autogenerate", False):
            script = directives[0]
            if script.upgrade_ops.is_empty():
                directives[:] = []
                logger.info("No changes in schema detected.")

    conf_args = current_app.extensions["migrate"].configure_args
    if conf_args.get("process_revision_directives") is None:
        conf_args["process_revision_directives"] = process_revision_directives

    connectable = get_engine()

    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=get_metadata(), **conf_args)

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
