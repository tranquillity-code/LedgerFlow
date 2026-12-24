"""在数据库所在机器上，将启用用户系统前的账单绑定到一个新账号。"""
from getpass import getpass

from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ledgerflow.auth import add_user
from ledgerflow.database import SessionLocal
from ledgerflow.transactions.models import DeduplicatedTransaction, Transaction


def claim(db: Session, username: str, password: str) -> tuple[int, int]:
    with db.begin():
        owner = add_user(db, username, password)
        counts = []
        for table in (Transaction, DeduplicatedTransaction):
            result = db.execute(update(table).where(table.user_id.is_(None)).values(user_id=owner.id))
            counts.append(result.rowcount)
        if not any(counts):
            raise ValueError("没有待绑定的历史账单，未创建账号")
    return counts[0], counts[1]


if __name__ == "__main__":
    name = input("历史账单所有者的新用户名：")
    password = getpass("密码：")
    if password != getpass("确认密码："):
        raise SystemExit("两次密码不一致")
    try:
        with SessionLocal() as session:
            raw, bills = claim(session, name, password)
    except IntegrityError:
        raise SystemExit("用户名已存在，请使用新用户名") from None
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    print(f"已绑定 {raw} 条原始流水、{bills} 条去重账单")
