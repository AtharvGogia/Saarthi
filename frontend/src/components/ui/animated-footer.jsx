import { ArrowRight, Shield } from 'lucide-react'
import BrandMark from '../BrandMark'
import { LANGUAGES } from '@/lib/translations'
import { usePrefersReducedMotion } from '@/hooks/usePrefersReducedMotion'

const AUTHORS = [
  { name: 'Atharv Gogia', url: 'https://github.com/AtharvGogia' },
  { name: 'Kunal Krishna', url: 'https://github.com/kunal12krishna' },
  { name: 'Arnav Shrivastava', url: 'https://github.com/Arnav-Shrivastava' },
]

const AnimatedFooter = ({ onStart, onFindSchemes, onSelectLanguage }) => {
  const prefersReducedMotion = usePrefersReducedMotion()

  return (
    <footer
      className="bg-[#0a0a0f] text-white relative flex flex-col w-full justify-between overflow-hidden"
    >
      {/* Radial glow at top */}
      <div
        aria-hidden="true"
        className="absolute top-0 left-1/2 -translate-x-1/2 w-[600px] max-w-full h-[300px] pointer-events-none"
        style={{
          backgroundImage: 'radial-gradient(ellipse at center top, rgba(255,153,51,0.06) 0%, transparent 70%)',
        }}
      />

      {/* Main content */}
      <div className="relative z-10 mx-auto max-w-6xl w-full px-4 sm:px-6 pt-16 pb-10">
        {/* Brand */}
        <div className="mb-12">
          <div className="flex items-center gap-2.5 mb-4">
            <BrandMark />
            <span className="font-bold text-xl tracking-tight">Saarthi</span>
          </div>
          <p className="mb-6 max-w-lg text-sm leading-relaxed text-white/65">
            Multilingual guide to Indian government schemes. Ask questions in your language or find the schemes you are eligible for.
          </p>
          <div className="flex items-center gap-1.5 text-xs text-white/60">
            <Shield className="h-3 w-3" />
            <span>Free to use, no sign-up needed</span>
          </div>
        </div>

        {/* Dotted separator */}
        <div className="border-t border-dotted border-white/[0.08] mb-10" />

        {/* Link Groups Grid */}
        <div className="grid grid-cols-1 gap-8 mb-12 sm:grid-cols-2">
          {/* Product */}
          <div>
            <h4 className="mb-4 text-[10px] font-semibold uppercase tracking-widest text-white/60">
              Product
            </h4>
            <ul className="space-y-2.5">
              <li>
                <button
                  type="button"
                  onClick={onStart}
                  className="inline-flex items-center gap-1.5 rounded-sm text-left text-sm text-white/65 transition-colors hover:text-white"
                >
                  Ask Saarthi <ArrowRight className="h-3.5 w-3.5" />
                </button>
              </li>
              <li>
                <button
                  type="button"
                  onClick={onFindSchemes}
                  className="rounded-sm text-left text-sm text-white/65 transition-colors hover:text-white"
                >
                  Find My Schemes
                </button>
              </li>
            </ul>
          </div>

          {/* Languages */}
          <div>
            <h4 className="mb-4 text-[10px] font-semibold uppercase tracking-widest text-white/60">
              Languages
            </h4>
            <ul className="grid grid-cols-2 gap-x-4 gap-y-2">
              {LANGUAGES.map(({ name }) => (
                <li key={name}>
                  <button
                    type="button"
                    onClick={() => (onSelectLanguage ? onSelectLanguage(name) : onStart?.())}
                    className="rounded-sm text-left text-sm text-white/65 transition-colors hover:text-white"
                  >
                    {name}
                  </button>
                </li>
              ))}
            </ul>
          </div>

        </div>

        {/* Dotted separator */}
        <div className="border-t border-dotted border-white/[0.08] mb-6" />

        {/* Bottom bar */}
        <div className="flex flex-col gap-3 text-xs text-white/60 sm:flex-row sm:items-center sm:justify-between">
          <div className="space-y-1 text-center sm:text-left">
            <p>
              Built by{' '}
              {AUTHORS.map((author, i) => (
                <span key={author.url}>
                  <a
                    href={author.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-white/65 hover:text-white hover:underline transition-colors"
                  >
                    {author.name}
                  </a>
                  {i < AUTHORS.length - 2 ? ', ' : i === AUTHORS.length - 2 ? ' & ' : ''}
                </span>
              ))}
            </p>
            <p>
              Continues the original Saarthi (
              <a
                href="https://github.com/kunal12krishna/Saarthi"
                target="_blank"
                rel="noopener noreferrer"
                className="text-white/55 hover:text-white hover:underline transition-colors"
              >
                kunal12krishna/Saarthi
              </a>
              {' · '}
              <a
                href="https://saarthi-zvd.pages.dev/"
                target="_blank"
                rel="noopener noreferrer"
                className="text-white/55 hover:text-white hover:underline transition-colors"
              >
                saarthi-zvd.pages.dev
              </a>
              )
            </p>
          </div>
          <button
            type="button"
            onClick={() => window.scrollTo({ top: 0, behavior: prefersReducedMotion ? 'instant' : 'smooth' })}
            className="self-center rounded-sm text-white/60 transition-colors hover:text-white sm:self-auto"
          >
            Back to top ↑
          </button>
        </div>
      </div>

    </footer>
  )
}

export default AnimatedFooter
