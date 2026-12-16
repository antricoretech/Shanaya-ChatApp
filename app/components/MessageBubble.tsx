import type { Message } from '../../lib/types';

export function MessageBubble({ message }: { message: Message }) {
  return <div className={`flex ${message.who === 'user' ? 'justify-end' : 'justify-start'}`}><div className={`max-w-[85%] whitespace-pre-wrap rounded-[20px] px-4 py-3 text-sm leading-7 sm:max-w-[70%] ${message.who === 'user' ? 'rounded-br-sm bg-rose text-midnight' : 'rounded-bl-sm bg-plum text-ivory'}`}>{message.text}</div></div>;
}
