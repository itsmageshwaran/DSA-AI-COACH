import React from 'react';
import { Lightbulb, Target, Zap, Clock, Sparkles } from 'lucide-react';
import { formatInlineText } from '../../lib/inlineMarkdown';

interface CoachMarkdownProps {
  content: string;
}

const CALLOUT_PREFIX_RE = /^(?:💡|🎯|⚡|🚀|🔍|🛡️|⏱️|💾|❓)?\s*(?:\*\*|__)?([A-Za-z\s/]+)(?:\*\*|__)?:\s*/iu;

function startsWithSection(line: string, icons: string[], keywords: string[]): boolean {
  const cleaned = icons.reduce((acc, icon) => acc.replace(icon, ''), line).trim();
  const matched = cleaned.match(/^(?:\*\*|__)?([A-Za-z\s/]+)/i);
  const heading = matched?.[1]?.trim().toLowerCase() ?? '';
  return keywords.some((kw) => heading.startsWith(kw));
}

export function CoachMarkdown({ content }: CoachMarkdownProps) {
  const trimmed = content.trim();

  if (!trimmed) {
    return <span className="text-text-muted italic">Thinking...</span>;
  }

  const lines = trimmed.split('\n');
  const renderedElements: React.ReactNode[] = [];
  let currentParagraph: string[] = [];

  const flushParagraph = (key: string) => {
    if (currentParagraph.length > 0) {
      const text = currentParagraph.join(' ').trim();
      if (text) {
        renderedElements.push(
          <p key={key} className="text-text-secondary leading-relaxed text-[13px] mb-2 last:mb-0">
            {formatInlineText(text)}
          </p>
        );
      }
      currentParagraph = [];
    }
  };

  lines.forEach((line, idx) => {
    const trimmedLine = line.trim();

    if (!trimmedLine) {
      flushParagraph(`p-break-${idx}`);
      return;
    }

    if (/^(We need to|Let's think|Thinking process|I need to guide|Plan:|Here is my thought|As a socratic|We should not)/i.test(trimmedLine)) {
      return;
    }

    if (startsWithSection(trimmedLine, ['💡', '🔍'], ['observation', 'insight', 'vulnerability', 'current state'])) {
      flushParagraph(`before-obs-${idx}`);
      renderedElements.push(
        <div key={`card-obs-${idx}`} className="my-2 p-3 rounded-xl bg-accent-subtle/60 border border-accent-border text-text-primary">
          <div className="flex items-center gap-1.5 font-bold text-[11px] uppercase tracking-wider text-accent mb-1">
            <Lightbulb className="w-3.5 h-3.5 shrink-0" />
            <span>Observation</span>
          </div>
          <div className="text-[13px] leading-relaxed text-text-primary">
            {formatInlineText(cleanLeadingLabel(trimmedLine))}
          </div>
        </div>
      );
      return;
    }

    if (startsWithSection(trimmedLine, ['🎯', '❓'], ['key question', 'question', 'next step', 'to consider'])) {
      flushParagraph(`before-q-${idx}`);
      renderedElements.push(
        <div key={`card-q-${idx}`} className="my-2 p-3 rounded-xl bg-surface-elevated border border-border text-text-primary">
          <div className="flex items-center gap-1.5 font-bold text-[11px] uppercase tracking-wider text-text-secondary mb-1">
            <Target className="w-3.5 h-3.5 shrink-0 text-accent" />
            <span>Key Question</span>
          </div>
          <div className="text-[13px] leading-relaxed text-text-primary font-medium">
            {formatInlineText(cleanLeadingLabel(trimmedLine))}
          </div>
        </div>
      );
      return;
    }

    if (startsWithSection(trimmedLine, ['⚡', '🚀', '💡', '🛡️'], ['hint', 'action', 'edge case', 'tip', 'recommendation'])) {
      flushParagraph(`before-h-${idx}`);
      renderedElements.push(
        <div key={`card-h-${idx}`} className="my-2 p-3 rounded-xl bg-success-subtle border border-success/25 text-text-primary">
          <div className="flex items-center gap-1.5 font-bold text-[11px] uppercase tracking-wider text-success mb-1">
            <Zap className="w-3.5 h-3.5 shrink-0" />
            <span>Actionable Hint</span>
          </div>
          <div className="text-[13px] leading-relaxed text-text-primary">
            {formatInlineText(cleanLeadingLabel(trimmedLine))}
          </div>
        </div>
      );
      return;
    }

    if (startsWithSection(trimmedLine, ['⏱️', '💾', '🚀'], ['time complexity', 'space complexity', 'target optimal'])) {
      flushParagraph(`before-comp-${idx}`);
      const isTime = trimmedLine.toLowerCase().includes('time');
      renderedElements.push(
        <div key={`card-comp-${idx}`} className="my-1.5 p-2.5 rounded-lg bg-surface-elevated border border-border flex items-start gap-2">
          {isTime ? <Clock className="w-4 h-4 text-accent mt-0.5 shrink-0" /> : <Sparkles className="w-4 h-4 text-accent mt-0.5 shrink-0" />}
          <div className="text-[12.5px] text-text-primary leading-relaxed">
            {formatInlineText(trimmedLine)}
          </div>
        </div>
      );
      return;
    }

    if (trimmedLine.startsWith('- ') || trimmedLine.startsWith('* ') || /^\d+\.\s/.test(trimmedLine)) {
      flushParagraph(`before-list-${idx}`);
      const listContent = trimmedLine.replace(/^([-*]|\d+\.)\s+/, '');
      renderedElements.push(
        <div key={`list-${idx}`} className="flex items-start gap-2 my-1 pl-1">
          <span className="w-1.5 h-1.5 rounded-full bg-accent mt-2 shrink-0" />
          <span className="text-text-secondary text-[13px] leading-relaxed">
            {formatInlineText(listContent)}
          </span>
        </div>
      );
      return;
    }

    currentParagraph.push(trimmedLine);
  });

  flushParagraph('final-flush');

  return (
    <div className="space-y-1 text-text-primary text-[13px] leading-relaxed">
      {renderedElements}
    </div>
  );
}

function cleanLeadingLabel(line: string): string {
  return line.replace(CALLOUT_PREFIX_RE, '').trim() || line;
}
