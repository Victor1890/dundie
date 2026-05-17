// const c = require("ansi-colors")
import * as c from "ansi-colors";

const requiredEnvs = [
  {
    key: "NEXT_PUBLIC_FRONTEND_URL",
    description: "The URL of your frontend.",
  },
  {
    key: "NEXT_PUBLIC_BACKEND_URL",
    description: "The URL of your backend.",
  },
  {
    key: "NEXT_PUBLIC_PROXY",
    description: "It indicate if the frontend is using a proxy.",
  },
  {
    key: "NEXT_PUBLIC_API_BASE_URL",
    description:
      "It told us the API Prefix URL. ej: https://api.example.com/api",
  },
];

export function checkEnvVariables() {
  const missingEnvs = requiredEnvs.filter((env) => {
    return !process.env[env.key];
  });

  if (missingEnvs.length > 0) {
    console.error(
      c.red.bold("\n🚫 Error: Missing required environment variables\n"),
    );

    missingEnvs.forEach((env) => {
      console.error(c.yellow(`  ${c.bold(env.key)}`));
      if (env.description) {
        console.error(c.dim(`    ${env.description}\n`));
      }
    });

    console.error(
      c.yellow(
        "\nPlease set these variables in your .env file or environment before starting the application.\n",
      ),
    );

    process.exit(1);
  }
}
