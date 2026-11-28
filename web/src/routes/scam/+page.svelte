<script lang="ts">
  import PageHeader from '$lib/components/PageHeader.svelte';
  import ScamCheck from '$lib/components/ScamCheck.svelte';
  import { session } from '$lib/session.svelte';
</script>

<PageHeader guide="scam" title="Scam Guard" subtitle="Is this message real? Check before you reply." />
<div class="relative z-10 mx-auto -mt-10 max-w-xl px-5">
  <ScamCheck api={session.api} say={session.say} />
</div>
