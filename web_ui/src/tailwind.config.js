if (typeof tailwind !== 'undefined') {
  tailwind.config = {
      darkMode: 'class',
      theme: {
        extend: {
          fontFamily: {
            sans: ['Inter', 'system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'sans-serif'],
            mono: ['JetBrains Mono', 'ui-monospace', 'SFMono-Regular', 'Menlo', 'Monaco', 'Consolas', 'monospace'],
          },
          colors: {
            canvas: '#0b0b0b',
            rail: '#080808',
            elevated: '#131313',
            panel: '#0f0f0f',
            hover: '#1b1b1b',
            line: '#1f1f1f',
            lineStrong: '#2e2e2e',
            ink: '#f4f4f5',
            inkMuted: '#8a8a8f',
            inkFaint: '#57575c',
          }
        }
      }
    };
}
