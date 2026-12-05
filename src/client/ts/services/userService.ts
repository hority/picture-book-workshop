import { User } from '../types';

class UserService {
    /**
     * 既にログイン中のユーザー情報を取得する
     */
    async getCurrentUser(): Promise<User|undefined> {
        const response = await fetch('./api/current_user', {
            method: 'GET',
            credentials: 'same-origin'
        });
        return await response.json();
    }

    async getList(includeDeleted: boolean = false): Promise<User[]> {
        const response = await fetch(`./api/users?include_deleted=${includeDeleted}`);
        return await response.json();
    }

    async add(body: any): Promise<User> {
        const response = await fetch('./api/users', {
            method: 'POST',
            credentials: 'same-origin',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(body)
        });
        return await response.json();
    }

    async update(key: number, body: any): Promise<User> {
        const response = await fetch(`./api/users/${key}`, {
            method: 'PUT',
            credentials: 'same-origin',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(body)
        });
        return await response.json();
    }
}

const service = new UserService();
export default service;