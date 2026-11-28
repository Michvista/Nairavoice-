<script lang="ts">
  import { goto } from '$app/navigation';
  import NairaEye from '$lib/components/NairaEye.svelte';
  import PageHeader from '$lib/components/PageHeader.svelte';
  import { session } from '$lib/session.svelte';
</script>

<PageHeader guide="eye" title="Naira Eye" subtitle={session.countMode ? 'Counting your notes' : 'Point the camera at a note'} />
<div class="relative z-10 mx-auto -mt-10 max-w-xl px-5">
  <NairaEye api={session.api} say={session.say} count={session.countMode} onclose={() => goto('/')} />
</div>
