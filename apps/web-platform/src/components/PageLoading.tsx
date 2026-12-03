// 화면 코드·로그인 확인을 기다리는 동안 빈 화면 대신 보여 주는 표시 (12/1, docs/로딩-속도-측정-2026-12-01.md 3절)
// label이 없으면 돌아가는 표시만 (스크린리더에는 "Loading")
export function PageLoading({ label }: { label?: string }) {
  return (
    <div className="page-loading" role="status" aria-live="polite">
      <span className="page-loading-spinner" aria-hidden="true" />
      {label ? <p>{label}</p> : <span className="visually-hidden">Loading</span>}
    </div>
  );
}
