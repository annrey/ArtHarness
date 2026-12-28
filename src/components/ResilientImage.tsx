import { useState } from 'react';
import { Image as ImageIcon } from 'lucide-react';

interface ResilientImageProps {
  src: string;
  alt: string;
  title?: string;
  accentHex?: string;
  className?: string;
}

export function ResilientImage({
  src,
  alt,
  title,
  accentHex = '#3B82F6',
  className = '',
}: ResilientImageProps) {
  const [failed, setFailed] = useState(false);

  if (!src || failed) {
    return (
      <div
        className={`flex flex-col items-center justify-center gap-2 bg-[#181B22] text-[#9CA3AF] select-none ${className}`}
        style={{
          backgroundImage: `radial-gradient(circle at 30% 25%, ${accentHex}24, transparent 60%)`,
        }}
        role="img"
        aria-label={alt}
      >
        <ImageIcon className="w-6 h-6 opacity-60" />
        <span className="text-xs font-medium text-[#D1D5DB] px-3 text-center truncate max-w-full">
          {title || alt}
        </span>
      </div>
    );
  }

  return (
    <img
      src={src}
      alt={alt}
      referrerPolicy="no-referrer"
      onError={() => setFailed(true)}
      className={className}
    />
  );
}
