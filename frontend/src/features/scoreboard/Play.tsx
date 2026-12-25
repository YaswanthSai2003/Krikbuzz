import { bigPlay, scoreStyle } from '../../utils/cricket'

const labels: Record<string, string> = {
  '0': 'Dot ball',
  '1': '1 run',
  '2': '2 runs',
  '3': '3 runs',
  Wd: 'Wide',
  Nb: 'No ball',
}
export function Play({ outcome, seq }: { outcome: string; seq: number }) {
  const text = bigPlay(outcome)
  return (
    <div className="clash">
      {text ? (
        <span key={seq} className={'hit ' + scoreStyle(outcome)}>
          {text}
          <span aria-hidden="true">{text}</span>
        </span>
      ) : labels[outcome] ? (
        <div key={seq} className="smallCall">
          <svg viewBox="0 0 88 28" aria-hidden="true">
            <path
              d="M0 13h32M13 18h17M18 8h14"
              stroke="currentColor"
              strokeLinecap="round"
              strokeWidth="2"
            />
            <g>
              <circle cx="44" cy="14" r="11" fill="#f5faff" />
              <path
                d="M37 5q13 5 14 18M34 9q11 5 13 16"
                stroke="#0c3369"
                strokeDasharray="2 1"
                strokeWidth="1.5"
                fill="none"
              />
            </g>
          </svg>
          <b>{labels[outcome]}</b>
        </div>
      ) : (
        <span className="vs" aria-label="Versus">
          VS
        </span>
      )}
    </div>
  )
}
