<script lang="ts">
	import { Sidebar, ChatPanel } from '$lib/components';
</script>

<div class="h-screen w-screen flex overflow-hidden bg-white dark:bg-gray-950">
	<Sidebar />
	<main class="flex-1 overflow-hidden">
		<ChatPanel />
	</main>
</div>
