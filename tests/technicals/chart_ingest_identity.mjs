import assert from 'node:assert/strict';
import test from 'node:test';
import {createHash} from 'node:crypto';
import {ArchiveInputError, verifyReceipts} from '../../site/lib/chart-store.mjs';
import {matchesWorkflow} from '../../site/api/technicals/chart-ingest.mjs';

const repo = 'mayank201181/Claudemacrotrades';
const main = 'refs/heads/main';
const claims = {
  repository: repo, repository_id: '1405340550', repository_owner_id: '266407286', ref: main,
  sub: 'repo:mayank201181@266407286/Claudemacrotrades@1405340550:ref:refs/heads/main',
  workflow_ref: repo + '/.github/workflows/technicals.yml@' + main, event_name: 'push'
};

test('the immutable Technicals identity is allowed for each main-branch trigger', () => {
  for (const event_name of ['push', 'schedule', 'workflow_dispatch']) {
    assert.equal(matchesWorkflow({...claims, event_name}), true);
  }
});

test('the signed claims must all bind to the configured main-branch workflow', () => {
  for (const [field, value] of [
    ['sub', 'repo:' + repo + ':ref:' + main],
    ['sub', claims.sub.replace('@1405340550', '@1')],
    ['repository_id', '1'], ['repository_owner_id', '1'], ['repository', 'different/repository'],
    ['ref', 'refs/heads/other'], ['workflow_ref', repo + '/.github/workflows/other.yml@' + main],
    ['event_name', 'pull_request']
  ]) {
    assert.equal(matchesWorkflow({...claims, [field]:value}), false, field);
  }
});

test('activation requires the root and its exact set of private study groups in the same build', () => {
  const root = 'a'.repeat(64), groups = ['b'.repeat(64),'c'.repeat(64)];
  const bound = createHash('sha256').update(groups.join(',')).digest('hex').slice(0,32);
  const receipts = new Set(['CADSEK.' + bound + '.' + root, ...groups.map(h => 'CADSEK.study.' + h)]);
  const manifest = {assets:{CADSEK:root},parts:{CADSEK:groups}};
  verifyReceipts(manifest,receipts);
  for (const missing of receipts)
    assert.throws(() => verifyReceipts(manifest,new Set([...receipts].filter(x => x !== missing))),ArchiveInputError);
  assert.throws(() => verifyReceipts({...manifest,parts:{CADSEK:groups.slice(1)}},receipts),ArchiveInputError);
  assert.throws(() => verifyReceipts({assets:manifest.assets},receipts),ArchiveInputError);
  verifyReceipts({assets:manifest.assets},new Set(['CADSEK.' + root]));
  assert.throws(() => verifyReceipts({assets:{CADSEK:groups[0]}},receipts),ArchiveInputError);
});
