'use client';

import React from 'react';

export function toLocalDateTimeInput(iso: string | null | undefined): string {
  if (!iso) return '';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '';
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export function fromLocalDateTimeInput(val: string): string | null {
  if (!val) return null;
  const d = new Date(val);
  return Number.isNaN(d.getTime()) ? null : d.toISOString();
}

function splitLocal(val: string): { date: string; time: string } {
  if (!val || !val.includes('T')) return { date: val || '', time: '' };
  const [date, time] = val.split('T');
  return { date: date || '', time: (time || '').slice(0, 5) };
}

function joinLocal(date: string, time: string, fallbackTime: string): string {
  if (!date) return '';
  return `${date}T${time || fallbackTime}`;
}

interface ScheduleFieldsProps {
  startsAt: string;
  endsAt: string;
  onChangeStartsAt: (next: string) => void;
  onChangeEndsAt: (next: string) => void;
}

export function ScheduleFields({
  startsAt,
  endsAt,
  onChangeStartsAt,
  onChangeEndsAt,
}: ScheduleFieldsProps) {
  const start = splitLocal(startsAt);
  const end = splitLocal(endsAt);

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
      <div className="rounded-xl border border-[#e5ddd5] p-2 space-y-1">
        <div className="flex items-center justify-between text-[11px] text-[#7A6B7D]">
          <span className="font-medium text-[#3D2430]">Starts At</span>
          {startsAt && (
            <button
              type="button"
              onClick={() => onChangeStartsAt('')}
              className="text-[10px] text-[#8F3557] hover:underline"
            >
              Clear
            </button>
          )}
        </div>
        <div className="grid grid-cols-2 gap-1.5">
          <input
            type="date"
            aria-label="Start Date"
            value={start.date}
            onChange={(e) => onChangeStartsAt(joinLocal(e.target.value, start.time, '00:00'))}
            className="w-full px-2 py-1.5 rounded-lg border border-[#e5ddd5] text-xs text-[#3D2430]"
          />
          <input
            type="time"
            aria-label="Start Time"
            value={start.time}
            disabled={!start.date}
            onChange={(e) => onChangeStartsAt(joinLocal(start.date, e.target.value, '00:00'))}
            className="w-full px-2 py-1.5 rounded-lg border border-[#e5ddd5] text-xs text-[#3D2430] disabled:opacity-40"
          />
        </div>
      </div>

      <div className="rounded-xl border border-[#e5ddd5] p-2 space-y-1">
        <div className="flex items-center justify-between text-[11px] text-[#7A6B7D]">
          <span className="font-medium text-[#3D2430]">Ends At</span>
          {endsAt && (
            <button
              type="button"
              onClick={() => onChangeEndsAt('')}
              className="text-[10px] text-[#8F3557] hover:underline"
            >
              Clear
            </button>
          )}
        </div>
        <div className="grid grid-cols-2 gap-1.5">
          <input
            type="date"
            aria-label="End Date"
            value={end.date}
            onChange={(e) => onChangeEndsAt(joinLocal(e.target.value, end.time, '23:59'))}
            className="w-full px-2 py-1.5 rounded-lg border border-[#e5ddd5] text-xs text-[#3D2430]"
          />
          <input
            type="time"
            aria-label="End Time"
            value={end.time}
            disabled={!end.date}
            onChange={(e) => onChangeEndsAt(joinLocal(end.date, e.target.value, '23:59'))}
            className="w-full px-2 py-1.5 rounded-lg border border-[#e5ddd5] text-xs text-[#3D2430] disabled:opacity-40"
          />
        </div>
      </div>
    </div>
  );
}
