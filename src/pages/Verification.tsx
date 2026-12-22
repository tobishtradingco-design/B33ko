import { VERIFICATION_ROWS, BUILD_ID } from '../docs/content';
import { Link } from 'react-router-dom';

const STYLE: Record<string, string> = {
  'VERIFIED': 'bg-green-100 text-green-900 border-green-300',
  'FAILED': 'bg-red-100 text-red-900 border-red-300',
  'BLOCKED': 'bg-amber-100 text-amber-900 border-amber-300',
  'MOCKED': 'bg-purple-100 text-purple-900 border-purple-300',
  'NOT TESTED': 'bg-stone-200 text-stone-700 border-stone-300',
};

export default function Verification() {
  return (
    <div>
      <h1 className="page-title">Verification</h1>
      <p className="page-sub">Exact results for {BUILD_ID}. Nothing is claimed without evidence.</p>
      <div className="mt-5 overflow-x-auto card !p-0">
        <table className="data">
          <thead><tr><th>Area</th><th>Check</th><th>Result</th><th>Evidence / next step</th></tr></thead>
          <tbody>
            {VERIFICATION_ROWS.map((r, i) => (
              <tr key={i}>
                <td className="whitespace-nowrap font-bold">{r.area}</td>
                <td>{r.check}</td>
                <td><span className={`inline-block whitespace-nowrap rounded-full border px-2.5 py-0.5 text-xs font-bold ${STYLE[r.result]}`}>{r.result}</span></td>
                <td className="text-sm text-[#57534e]">{r.evidence}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="mt-4 text-sm text-[#57534e]">Missing for full production verification: TELEGRAM_BOT_TOKEN + allow-list, provider API keys, ADMIN_API_KEY, original ZIP sources, preview dashboard source, load/security testing. <Link to="/docs" className="font-bold underline">Docs & recovery →</Link></p>
    </div>
  );
}
