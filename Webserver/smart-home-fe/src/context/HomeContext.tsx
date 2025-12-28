/**
 * Home Context
 * 
 * Global context for managing multiple homes, current home selection,
 * and home switching functionality.
 */

import React, { createContext, useContext, useState, useEffect, ReactNode } from 'react';
import { api } from '../api/client';
import type { Home } from '../types';

interface HomeContextType {
    homes: Home[];
    currentHomeId: number | null;
    currentHome: Home | null;
    isLoading: boolean;
    switchHome: (homeId: number) => void;
    refreshHomes: () => Promise<void>;
}

const HomeContext = createContext<HomeContextType | undefined>(undefined);

const CURRENT_HOME_KEY = 'smart_home_current_home_id';

export const HomeProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
    const [homes, setHomes] = useState<Home[]>([]);
    const [currentHomeId, setCurrentHomeId] = useState<number | null>(null);
    const [isLoading, setIsLoading] = useState(true);

    // Check if user is authenticated by looking for token
    const isAuthenticated = () => {
        return !!localStorage.getItem('auth_token');
    };

    // Load homes on mount, but only if authenticated
    useEffect(() => {
        if (isAuthenticated()) {
            loadHomes();
        } else {
            // Not authenticated, skip loading and set loading to false
            setIsLoading(false);
        }

        // Listen for storage changes (e.g., when user logs in from another tab)
        const handleStorageChange = (e: StorageEvent) => {
            if (e.key === 'auth_token') {
                if (e.newValue) {
                    // Token was added (login) - reload homes
                    loadHomes();
                } else {
                    // Token was removed (logout) - clear homes
                    setHomes([]);
                    setCurrentHomeId(null);
                }
            }
        };

        // Listen for custom login event (fired from same tab)
        const handleLoginEvent = () => {
            loadHomes();
        };

        window.addEventListener('storage', handleStorageChange);
        window.addEventListener('userLoggedIn', handleLoginEvent);

        return () => {
            window.removeEventListener('storage', handleStorageChange);
            window.removeEventListener('userLoggedIn', handleLoginEvent);
        };
    }, []);

    // Restore current home from localStorage
    useEffect(() => {
        if (homes.length > 0 && currentHomeId === null) {
            const savedHomeId = localStorage.getItem(CURRENT_HOME_KEY);
            if (savedHomeId) {
                const homeId = parseInt(savedHomeId, 10);
                const homeExists = homes.some(h => h.id === homeId);
                if (homeExists) {
                    setCurrentHomeId(homeId);
                } else {
                    // Saved home doesn't exist, default to first home
                    setCurrentHomeId(homes[0].id);
                    localStorage.setItem(CURRENT_HOME_KEY, homes[0].id.toString());
                }
            } else {
                // No saved home, default to first
                setCurrentHomeId(homes[0].id);
                localStorage.setItem(CURRENT_HOME_KEY, homes[0].id.toString());
            }
        }
    }, [homes, currentHomeId]);

    const loadHomes = async () => {
        try {
            setIsLoading(true);
            const data = await api.getHomes();
            
            if (data && data.length > 0) {
                setHomes(data);
                
                // If there's no current home selected, select the first one
                if (currentHomeId === null) {
                    setCurrentHomeId(data[0].id);
                    localStorage.setItem(CURRENT_HOME_KEY, data[0].id.toString());
                }
            } else {
                setHomes([]);
                // You might want to unset the current home if the list is empty
                if (currentHomeId !== null) {
                    setCurrentHomeId(null);
                    localStorage.removeItem(CURRENT_HOME_KEY);
                }
            }
        } catch (error) {
            console.error('Failed to load homes:', error);
            // Don't modify homes state on error to keep UI stable if it was previously loaded
            // or maybe set to empty if critical failure handling is needed
        } finally {
            setIsLoading(false);
        }
    };

    const switchHome = (homeId: number) => {
        const homeExists = homes.some(h => h.id === homeId);
        if (homeExists) {
            setCurrentHomeId(homeId);
            localStorage.setItem(CURRENT_HOME_KEY, homeId.toString());

            // Trigger a custom event for other components to listen to
            window.dispatchEvent(new CustomEvent('homeChanged', { detail: { homeId } }));
        } else {
            console.error(`Home with id ${homeId} not found`);
        }
    };

    const refreshHomes = async () => {
        await loadHomes();
    };

    const currentHome = homes.find(h => h.id === currentHomeId) || null;

    const value: HomeContextType = {
        homes,
        currentHomeId,
        currentHome,
        isLoading,
        switchHome,
        refreshHomes,
    };

    return <HomeContext.Provider value={value}>{children}</HomeContext.Provider>;
};

export const useHome = (): HomeContextType => {
    const context = useContext(HomeContext);
    if (context === undefined) {
        throw new Error('useHome must be used within a HomeProvider');
    }
    return context;
};
