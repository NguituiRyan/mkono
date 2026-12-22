// Evolution search (CMA-ES). It proposes a batch of movements, sees their scores, shifts toward the better ones,
// and learns which joints should move together. No neural network.
import { N } from './arm.ts';
import type { Genome } from './arm.ts';
export const BATCH = 16;
const MU = 8;
const zeros = () => Array.from({ length: N }, () => Array(N).fill(0) as number[]);

/** Eigenvectors (columns of V) and eigenvalues of a small symmetric matrix, by Jacobi rotations. */
function eigen(A0: number[][]): { V: number[][]; d: number[] } {
  const A = A0.map((r) => [...r]), V = zeros().map((r, i) => { r[i] = 1; return r; });
  for (let sweep = 0; sweep < 12; sweep++) {
    let off = 0; for (let p = 0; p < N; p++) for (let q = p + 1; q < N; q++) off += A[p][q] ** 2; if (off < 1e-20) break;
    for (let p = 0; p < N; p++) for (let q = p + 1; q < N; q++) {
      if (Math.abs(A[p][q]) < 1e-15) continue; const th = (A[q][q] - A[p][p]) / (2 * A[p][q]), t = Math.sign(th || 1) / (Math.abs(th) + Math.sqrt(th * th + 1)), c = 1 / Math.sqrt(t * t + 1), s = t * c;
      for (let k = 0; k < N; k++) { const a = A[k][p], b = A[k][q]; A[k][p] = c * a - s * b; A[k][q] = s * a + c * b; }
      for (let k = 0; k < N; k++) { const a = A[p][k], b = A[q][k]; A[p][k] = c * a - s * b; A[q][k] = s * a + c * b; }
      for (let k = 0; k < N; k++) { const a = V[k][p], b = V[k][q]; V[k][p] = c * a - s * b; V[k][q] = s * a + c * b; }
    }
  }
  return { V, d: A.map((r, i) => Math.max(1e-14, r[i])) };
}

export class Search {
  mean: number[]; generation = 0; private C = zeros().map((r, i) => { r[i] = 1; return r; }); private E = eigen(this.C);
  private pc = Array(N).fill(0); private ps = Array(N).fill(0); private sigma: number; private y: number[][] = []; private seed: number;
  private w: number[]; private me: number; private cs: number; private ds: number; private cc: number; private c1: number; private cm: number; private chi: number;
  constructor(seed: number, sigma = 0.5) {
    this.seed = seed | 0; this.sigma = sigma; this.mean = Array.from({ length: N }, () => 0.5 * this.normal());
    const w = Array.from({ length: MU }, (_, i) => Math.log(MU + 0.5) - Math.log(i + 1)), sum = w.reduce((a, b) => a + b); this.w = w.map((v) => v / sum); const me = (this.me = 1 / this.w.reduce((a, b) => a + b * b, 0));
    this.cs = (me + 2) / (N + me + 5); this.ds = 1 + this.cs; this.cc = (4 + me / N) / (N + 4 + (2 * me) / N); this.c1 = 2 / ((N + 1.3) ** 2 + me); this.cm = Math.min(1 - this.c1, (2 * (me - 2 + 1 / me)) / ((N + 2) ** 2 + me)); this.chi = Math.sqrt(N) * (1 - 1 / (4 * N));
  }
  private rand() { this.seed = (this.seed + 0x6d2b79f5) | 0; let t = Math.imul(this.seed ^ (this.seed >>> 15), 1 | this.seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }
  private normal() { return Math.sqrt(-2 * Math.log(this.rand() + 1e-12)) * Math.cos(2 * Math.PI * this.rand()); }
  ask(): Genome[] {
    const { V, d } = this.E;
    this.y = Array.from({ length: BATCH }, () => { const z = d.map((v) => Math.sqrt(v) * this.normal()); return V.map((r) => r.reduce((a, v, k) => a + v * z[k], 0)); });
    return this.y.map((y) => this.mean.map((v, j) => v + this.sigma * y[j]));
  }
  tell(fits: number[]) {
    const top = fits.map((f, i) => [f, i]).sort((a, b) => b[0] - a[0] || a[1] - b[1]).slice(0, MU).map((v) => this.y[v[1]]), { V, d } = this.E;
    const yw = this.mean.map((_, j) => top.reduce((a, y, i) => a + this.w[i] * y[j], 0)); yw.forEach((v, j) => { this.mean[j] += this.sigma * v; });
    const u = d.map((v, k) => yw.reduce((a, b, j) => a + V[j][k] * b, 0) / Math.sqrt(v)), white = V.map((r) => r.reduce((a, v, k) => a + v * u[k], 0)); // C^-1/2 yw
    const cs = this.cs, cc = this.cc; this.ps = this.ps.map((v, j) => (1 - cs) * v + Math.sqrt(cs * (2 - cs) * this.me) * white[j]); const len = Math.hypot(...this.ps);
    const on = len / Math.sqrt(1 - (1 - cs) ** (2 * (this.generation + 1))) < (1.4 + 2 / (N + 1)) * this.chi ? 1 : 0; this.pc = this.pc.map((v, j) => (1 - cc) * v + on * Math.sqrt(cc * (2 - cc) * this.me) * yw[j]);
    for (let i = 0; i < N; i++) for (let j = 0; j <= i; j++) { let r = 0; top.forEach((y, k) => { r += this.w[k] * y[i] * y[j]; }); this.C[i][j] = this.C[j][i] = (1 - this.c1 - this.cm) * this.C[i][j] + this.c1 * this.pc[i] * this.pc[j] + this.cm * r; }
    this.sigma *= Math.exp((cs / this.ds) * (len / this.chi - 1)); this.generation++; this.E = eigen(this.C);
  }
}
