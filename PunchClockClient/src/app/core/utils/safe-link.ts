export function safeInternalLink(link: string | null | undefined): string | null {
  if (typeof link !== 'string') {
    return null;
  }
  return link.startsWith('/') && !link.startsWith('//') && !link.includes('://') ? link : null;
}
