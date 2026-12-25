export function MatchLoading({ warning }: { warning: string }) {
  return (
    <main className={'matchBoot' + (warning ? ' isRetrying' : '')} aria-label="Krikbuzz Live">
      <div className="matchBootContent">
        <div className="bootBrand">
          <img src="/mark.svg" alt="" width="43" height="34" />
          Krikbuzz <em>LIVE</em>
        </div>
        <div className="bootOrbit" aria-hidden="true">
          <i className="bootBall" />
        </div>
        <div className="bootMatch">
          <img src="/IND.svg" alt="" width="24" height="16" /> India <span>vs</span> Australia
          <img src="/AUS.svg" alt="" width="24" height="16" />
        </div>
        <div role="status">
          <h1>{warning ? 'Waiting for connection' : 'Connecting to the match'}</h1>
          <p>{warning || 'Getting the live score and latest deliveries.'}</p>
        </div>
        {warning ? (
          <button className="bootRetry" onClick={() => location.reload()}>
            Retry now
          </button>
        ) : (
          <div className="bootProgress" aria-hidden="true" />
        )}
      </div>
    </main>
  )
}
