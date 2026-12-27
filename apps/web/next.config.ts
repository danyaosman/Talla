export default { devIndicators: false, distDir: process.env.NEXT_PUBLIC_STUDIO_TEST === "1" ? ".next-test" : process.env.NEXT_PUBLIC_LAB === "1" ? ".next-lab" : ".next" };
