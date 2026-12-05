const path = require("path");
const ESLintPlugin = require('eslint-webpack-plugin');
const MiniCssExtractPlugin = require('mini-css-extract-plugin');
const CssMinimizerPlugin = require("css-minimizer-webpack-plugin");
module.exports = (env, argv) => {
    const config = {
        entry: "./ts/index.tsx",
        output: {
            path: path.join(__dirname, "../server/static"),
            filename: "index.js",
        },
        module: {
            rules: [{
                test: /\.tsx?$/,
                use: 'ts-loader'
            },{ 
                test: /\.css$/,
                use: [
                    MiniCssExtractPlugin.loader,
                    { loader: "css-loader" },
                    { loader: 'postcss-loader' }
                ]
            }]
        },
        optimization: {
            minimizer: [new CssMinimizerPlugin()],
        },
        resolve: {
            extensions: [
                ".ts",
                ".tsx",
                ".js"
            ]
        },
        plugins: [
            new ESLintPlugin({
                extensions: ['.ts', '.tsx', '.js'],
                exclude: 'node_modules'
            }),
            new MiniCssExtractPlugin({
                filename: './css/main.css',
            }),
        ]
    };
    if (argv.mode === "development") {
        config.devtool = "source-map";
        config.cache = true;
        config.watch = true;
        config.watchOptions = {
            ignored: /node_modules/,
            poll: 1000,
        };
    } else if (argv.mode === "production") {
        config.cache = false;
        config.watch = false;
    }
    return config;
};