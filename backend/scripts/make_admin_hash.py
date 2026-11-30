"""관리자 비밀번호 → .env에 넣을 argon2 해시 (관리자 페이지, 11/30).

실행: uv run python backend/scripts/make_admin_hash.py
  → 비밀번호를 두 번 묻고 `ADMIN_PASSWORD_HASH=...` 한 줄을 출력. 원문 비밀번호는 어디에도 저장하지 않음
.env에 ADMIN_EMAIL=관리자이메일 과 함께 넣고 서버를 다시 시작
"""

import getpass

from pwdlib import PasswordHash

if __name__ == "__main__":
    pw = getpass.getpass("관리자 비밀번호 (8자 이상): ")
    if len(pw) < 8 or pw != getpass.getpass("한 번 더: "):
        raise SystemExit("8자 이상, 두 번 같게 입력하세요")
    # $가 들어 있어 .env에서는 작은따옴표로 감쌈
    print(f"ADMIN_PASSWORD_HASH='{PasswordHash.recommended().hash(pw)}'")
