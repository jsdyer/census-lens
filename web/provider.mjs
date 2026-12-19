export function providerNote(key, receipts, checkedAt, now = Date.now()) {
  const matches = Array.isArray(receipts) ? receipts.filter(r => r?.key === key) : [];
  const receipt = matches.length === 1 && matches[0];
  if (!receipt || !Number.isFinite(Date.parse(receipt.checkedAt))) {
    return 'The latest provider check could not be verified.';
  }
  if (receipt.status !== 'ok') return 'The latest provider check failed. Showing the last verified edition.';
  if (receipt.checkedAt !== checkedAt || receipt.lastSuccessAt !== checkedAt) {
    return 'The latest provider check and this edition have different dates. Reload to check for updates.';
  }
  return now - Date.parse(checkedAt) > 192 * 3600000 ? 'The weekly source check is overdue.' : '';
}
