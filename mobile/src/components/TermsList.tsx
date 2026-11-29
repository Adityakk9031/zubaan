import Ionicons from '@expo/vector-icons/Ionicons';
import { View } from 'react-native';
import { FIELD, fieldValue } from '../lib/format';
import type { Deal } from '../lib/types';
import { C, IconTile, s, T, type IconName } from './ui';

const SITE = ['rate', 'days', 'payday', 'advance', 'advance_cut_per_day', 'site', 'work_type'] as const;
const GHAR = ['rate', 'payday', 'leave_allowed_per_month', 'advance', 'advance_cut_per_day', 'work_type', 'site'] as const;

/** Deal terms as big icon tiles. Missing fields show "?", mismatches show both values. */
export function TermsList({ deal }: { deal: Deal }) {
  const missing = new Set(deal.pending?.missing_fields ?? []);
  const mism = Object.fromEntries((deal.pending?.mismatches ?? []).map((m) => [m.field, m]));
  // site is optional in ghar mode: show it only when it was said
  const fields = (deal.mode === 'ghar' ? GHAR : SITE).filter((f) => !(deal.mode === 'ghar' && f === 'site' && deal.site == null));
  return (
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 10 }}>
      {fields.map((f) => {
        const meta = FIELD[f];
        const m = mism[f];
        const isMissing = missing.has(f);
        let value = fieldValue(f, deal[f]);
        if (f === 'rate' && deal.rate != null && deal.rate_unit) value += ` ${fieldValue('rate_unit', deal.rate_unit)}`;
        const label = f === 'advance_cut_per_day' && deal.mode === 'ghar' ? 'महीने की कटौती · Cut/month' : meta.label;
        const wide = f === 'rate' || f === 'site' || f === 'work_type' || !!m;
        const tint = m ? C.warn : isMissing ? C.muted : C.brand;
        return (
          <View key={f} style={{
            ...(wide ? { width: '100%' } : { flexGrow: 1, flexBasis: '40%' }), backgroundColor: m ? C.warnSoft : C.bg, borderRadius: 18, padding: 12, gap: 6,
            borderWidth: isMissing ? 2 : 0, borderStyle: 'dashed', borderColor: C.line,
          }}>
            <View style={[s.row, { gap: 8 }]}>
              <IconTile icon={meta.icon as IconName} color={tint} size={30} />
              <T kind="small" style={{ flex: 1 }} numberOfLines={1}>{label}</T>
              {m ? <Ionicons name="git-compare" size={18} color={C.warn} /> : null}
            </View>
            {m ? (
              <T kind="h2" style={{ color: C.warn }}>{fieldValue(f, m.worker_said)}  ≠  {fieldValue(f, m.other_said)}</T>
            ) : (
              <T kind="h2" style={{ color: isMissing ? C.muted : C.ink, fontSize: f === 'rate' ? 26 : 19 }}>
                {isMissing ? '?' : value}
              </T>
            )}
          </View>
        );
      })}
    </View>
  );
}
