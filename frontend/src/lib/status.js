// The plan's status in friendly words, with the chip style that goes with it.
export const STATUS = {
  planned: { chip: 'good', label: 'Everything fits' },
  stretched: { chip: 'tight', label: 'A little tight' },
  late: { chip: 'bad', label: 'Running late' },
  impossible: { chip: 'bad', label: 'Needs a change' },
}

export function statusOf(status) {
  return STATUS[status] || null
}
