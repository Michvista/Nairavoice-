<script lang="ts">
  import { page } from '$app/state';
  import Icon, { type IconName } from '$lib/icons/Icon.svelte';

  const items: { href: string; label: string; icon: IconName }[] = [
    { href: '/', label: 'Home', icon: 'home' },
    { href: '/send', label: 'Send', icon: 'send' },
    { href: '/account', label: 'Account', icon: 'wallet' },
    { href: '/eye', label: 'Naira Eye', icon: 'eye' },
    { href: '/more', label: 'More', icon: 'settings' }
  ];
</script>

<nav aria-label="Main" class="fixed inset-x-0 bottom-0 z-20 border-t border-line bg-card pb-[env(safe-area-inset-bottom)]">
  <ul class="mx-auto grid max-w-xl grid-cols-5">
    {#each items as item}
      {@const current = item.href === '/more' ? ['/more', '/contacts', '/scam', '/settings', '/help'].includes(page.url.pathname) : page.url.pathname === item.href}
      <li>
        <a
          href={item.href}
          aria-current={current ? 'page' : undefined}
          class="flex min-h-18 flex-col items-center justify-center gap-1 py-2 text-xs font-semibold sm:text-sm {current ? 'text-primary' : 'text-muted'}"
        >
          <span class="flex h-9 w-14 items-center justify-center rounded-full {current ? 'bg-soft' : ''}">
            <Icon name={item.icon} size={26} />
          </span>
          {item.label}
        </a>
      </li>
    {/each}
  </ul>
</nav>
