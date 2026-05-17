import type { NextConfig } from "next";
import { checkEnvVariables } from "./check-env-variables";

checkEnvVariables();

const nextConfig: NextConfig = {};

export default nextConfig;
