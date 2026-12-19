import { startSupervisor } from "./support/supervisor";

export default async function globalSetup() {
	const supervisor = await startSupervisor();
	return () => supervisor.close();
}
